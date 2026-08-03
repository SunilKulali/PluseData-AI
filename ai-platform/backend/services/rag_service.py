"""
RAG Service — LangChain + FAISS + RAG
Full pipeline: document loading → chunking → embedding → FAISS indexing → retrieval → model generation
"""

import os
import json
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

import pandas as pd

from langchain_community.document_loaders import (
    CSVLoader, UnstructuredExcelLoader, JSONLoader,
    TextLoader, PyPDFLoader
)
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain.chains import ConversationalRetrievalChain
from langchain.memory import ConversationBufferWindowMemory
from langchain.prompts import PromptTemplate
from openai import OpenAI

from config import settings

logger = logging.getLogger(__name__)

OPENAI_API_KEY = settings.OPENAI_API_KEY
FAISS_INDEX_PATH = settings.FAISS_INDEX_PATH

SYSTEM_PROMPT = """You are a Senior Data Analyst and BI Engineer.
Work ONLY with the latest uploaded dataset context provided below.

Your responsibilities:
- understand schema, measures, dimensions, and date fields
- identify cleaning issues, missing values, duplicates, and inconsistencies
- detect the business domain automatically (sales, finance, HR, events, etc.)
- generate dataset-specific KPIs, time intelligence, and chart suggestions
- never reuse prior datasets or cached assumptions
- if the answer is not grounded in the uploaded dataset, say so clearly

Be concise, accurate, and cite specific fields or values when possible.

Context:
{context}

Chat History:
{chat_history}

Question: {question}
Answer:"""


class RAGService:
    def __init__(self):
        self.embeddings = None
        self.vectorstore = None
        self.chain = None
        self.last_init_error: Optional[str] = None
        self.active_dataset: Optional[str] = None
        self.fallback_dataframe: Optional[pd.DataFrame] = None
        self.fallback_text: Optional[str] = None
        self.memory = ConversationBufferWindowMemory(
            memory_key="chat_history",
            output_key="answer",
            return_messages=True,
            k=10,
        )
        self._init_embeddings()

    def _init_embeddings(self):
        if not OPENAI_API_KEY:
            self.last_init_error = "OPENAI_API_KEY is not set."
            logger.warning("OPENAI_API_KEY not set — RAG will use mock responses")
            return
        try:
            self.embeddings = OpenAIEmbeddings(
                openai_api_key=OPENAI_API_KEY,
                model=settings.OPENAI_EMBEDDING_MODEL,
            )
            self.last_init_error = None
            logger.info("✓ OpenAI embeddings initialized successfully")
            # Load existing index if available
            if Path(FAISS_INDEX_PATH).exists() and Path(FAISS_INDEX_PATH).is_dir():
                try:
                    self.vectorstore = FAISS.load_local(
                        FAISS_INDEX_PATH, self.embeddings, allow_dangerous_deserialization=True
                    )
                    self._build_chain()
                    logger.info("✓ Loaded existing FAISS index")
                except Exception as e:
                    logger.warning(f"Could not load FAISS index: {e}. Will create new one on first upload.")
                    self.vectorstore = None
            else:
                logger.info("FAISS index not found — will be created when first dataset is uploaded")
        except Exception as e:
            self.last_init_error = str(e)
            logger.error(f"❌ Embedding initialization error: {e}")
            logger.error("Make sure OPENAI_API_KEY is valid and accessible")
            self.embeddings = None

    def _get_loader(self, path: str, ext: str):
        loaders = {
            ".csv": lambda: CSVLoader(path, encoding="utf-8"),
            ".xlsx": lambda: UnstructuredExcelLoader(path, mode="elements"),
            ".json": lambda: JSONLoader(path, jq_schema=".", text_content=False),
            ".txt": lambda: TextLoader(path, encoding="utf-8"),
            ".pdf": lambda: PyPDFLoader(path),
        }
        if ext not in loaders:
            raise ValueError(f"Unsupported file type: {ext}")
        return loaders[ext]()

    def _load_fallback_dataset(self, path: str, ext: str, filename: str) -> Dict[str, Any]:
        self.fallback_dataframe = None
        self.fallback_text = None

        try:
            if ext == ".csv":
                df = pd.read_csv(path)
                self.fallback_dataframe = df
                return {"status": "fallback", "filename": filename, "documents_loaded": 1, "rows": len(df), "columns": list(df.columns)}
            if ext == ".xlsx":
                df = pd.read_excel(path)
                self.fallback_dataframe = df
                return {"status": "fallback", "filename": filename, "documents_loaded": 1, "rows": len(df), "columns": list(df.columns)}
            if ext == ".json":
                with open(path, "r", encoding="utf-8") as fh:
                    payload = json.load(fh)
                if isinstance(payload, list) and all(isinstance(item, dict) for item in payload):
                    df = pd.DataFrame(payload)
                    self.fallback_dataframe = df
                    return {"status": "fallback", "filename": filename, "documents_loaded": 1, "rows": len(df), "columns": list(df.columns)}
                self.fallback_text = json.dumps(payload)[:4000]
                return {"status": "fallback", "filename": filename, "documents_loaded": 1, "rows": 1, "columns": []}
            if ext in {".txt", ".pdf"}:
                with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                    self.fallback_text = fh.read()[:4000]
                return {"status": "fallback", "filename": filename, "documents_loaded": 1, "rows": 1, "columns": []}
        except Exception as exc:
            logger.warning("Fallback dataset loading failed for %s: %s", filename, exc)

        return {"status": "fallback", "filename": filename, "documents_loaded": 1, "rows": 0, "columns": []}

    def _fallback_answer(self, message: str) -> Dict[str, Any]:
        msg = (message or "").lower()
        if self.fallback_dataframe is not None:
            df = self.fallback_dataframe
            columns = [c.lower() for c in df.columns]
            numeric_candidates = [col for col in df.columns if pd.api.types.is_numeric_dtype(df[col])]

            if any(term in msg for term in ["total", "sum", "overall", "grand"]):
                for candidate in ["revenue", "sales", "amount", "profit", "total"]:
                    match = next((col for col in df.columns if col.lower() == candidate), None)
                    if match and pd.api.types.is_numeric_dtype(df[match]):
                        return {
                            "response": f"Local fallback analysis: the total for {match} is {df[match].sum():,.2f} across {len(df)} rows.",
                            "sources": [self.active_dataset or "uploaded dataset"],
                            "tokens_used": 0,
                        }
                if numeric_candidates:
                    return {
                        "response": f"Local fallback analysis: the total for {numeric_candidates[0]} is {df[numeric_candidates[0]].sum():,.2f} across {len(df)} rows.",
                        "sources": [self.active_dataset or "uploaded dataset"],
                        "tokens_used": 0,
                    }

            if any(term in msg for term in ["count", "rows", "size", "how many"]):
                return {
                    "response": f"Local fallback analysis: the uploaded dataset has {len(df)} rows and {len(df.columns)} columns.",
                    "sources": [self.active_dataset or "uploaded dataset"],
                    "tokens_used": 0,
                }

            if any(term in msg for term in ["column", "columns", "schema"]):
                return {
                    "response": f"Local fallback analysis: available columns are {', '.join(map(str, df.columns))}.",
                    "sources": [self.active_dataset or "uploaded dataset"],
                    "tokens_used": 0,
                }

            summary = f"Local fallback analysis: the uploaded dataset has {len(df)} rows and columns {', '.join(map(str, df.columns))}."
            return {
                "response": summary + " I can still answer basic questions like totals, row counts, and column names from the uploaded data.",
                "sources": [self.active_dataset or "uploaded dataset"],
                "tokens_used": 0,
            }

        if self.fallback_text:
            return {
                "response": f"Local fallback analysis: I loaded the uploaded text content and can answer basic questions from it. Preview: {self.fallback_text[:300]}",
                "sources": [self.active_dataset or "uploaded dataset"],
                "tokens_used": 0,
            }

        return {
            "response": "Local fallback analysis is available, but no readable dataset content was found in the upload.",
            "sources": [self.active_dataset or "uploaded dataset"],
            "tokens_used": 0,
        }

    async def index_document(self, path: str, filename: str, ext: str) -> Dict:
        try:
            # Always start fresh for the newly uploaded dataset
            self.memory.clear()
            self.vectorstore = None
            self.chain = None
            self.active_dataset = filename
            self.fallback_dataframe = None
            self.fallback_text = None

            if self.embeddings:
                loader = self._get_loader(path, ext)
                documents = loader.load()

                splitter = RecursiveCharacterTextSplitter(
                    chunk_size=1000,
                    chunk_overlap=200,
                    separators=["\n\n", "\n", ",", " "],
                )
                chunks = splitter.split_documents(documents)

                # Add metadata
                for chunk in chunks:
                    chunk.metadata["source"] = filename

                # Build a brand-new index for the latest dataset only
                self.vectorstore = FAISS.from_documents(chunks, self.embeddings)
                self.vectorstore.save_local(FAISS_INDEX_PATH)
                self._build_chain()

                logger.info(f"Indexed {len(chunks)} chunks from {filename}")
                return {
                    "status": "success",
                    "filename": filename,
                    "chunks_indexed": len(chunks),
                    "documents_loaded": len(documents),
                }

            fall_back = self._load_fallback_dataset(path, ext, filename)
            logger.info("Falling back to local analysis for %s", filename)
            return {
                "status": "fallback",
                "filename": filename,
                "chunks_indexed": 0,
                "documents_loaded": fall_back.get("documents_loaded", 1),
                "message": "OpenAI indexing unavailable; local fallback analysis is active.",
            }
        except Exception as e:
            self.last_init_error = str(e)
            logger.error("Indexing failed for %s: %s", filename, e)
            lower_error = str(e).lower()

            if "insufficient_quota" in lower_error or "quota" in lower_error:
                message = "OpenAI quota exceeded. Using local fallback analysis instead."
            elif "model_not_found" in lower_error or "does not exist" in lower_error:
                message = f"OpenAI model `{settings.OPENAI_EMBEDDING_MODEL}` is unavailable for this account. Using local fallback analysis instead."
            else:
                message = f"Document indexing failed: {e}"

            fallback = self._load_fallback_dataset(path, ext, filename)
            return {
                "status": "fallback",
                "filename": filename,
                "chunks_indexed": 0,
                "documents_loaded": fallback.get("documents_loaded", 1),
                "message": message,
            }

    def _build_chain(self):
        if not self.embeddings or not self.vectorstore:
            logger.warning("Cannot build chain: embeddings or vectorstore not initialized")
            return
            
        try:
            llm = ChatOpenAI(
                openai_api_key=OPENAI_API_KEY,
                model=settings.OPENAI_MODEL,
                temperature=settings.OPENAI_TEMPERATURE,
                max_tokens=settings.OPENAI_MAX_TOKENS,
            )
            prompt = PromptTemplate(
                input_variables=["context", "chat_history", "question"],
                template=SYSTEM_PROMPT,
            )
            retriever = self.vectorstore.as_retriever(
                search_type="mmr",
                search_kwargs={"k": 6, "fetch_k": 20},
            )
            self.chain = ConversationalRetrievalChain.from_llm(
                llm=llm,
                retriever=retriever,
                memory=self.memory,
                return_source_documents=True,
                combine_docs_chain_kwargs={"prompt": prompt},
                output_key="answer",
            )
            logger.info(f"✓ RAG chain built successfully with {settings.OPENAI_MODEL}")
        except Exception as e:
            self.last_init_error = str(e)
            logger.error(f"❌ Error building chain: {e}")
            self.chain = None

    async def query(self, message: str, history: List[Dict]) -> Dict:
        if not self.chain:
            if self.fallback_dataframe is not None or self.fallback_text is not None:
                return self._fallback_answer(message)
            # When the RAG chain is not available, avoid echoing the user's message
            # back inside the returned text. Return a clear unavailable state instead
            # so callers (like the KPI explain endpoint) can handle it gracefully.
            if not OPENAI_API_KEY:
                return {
                    "response": "[⚠️ DEMO MODE] OPENAI_API_KEY not configured; AI explanations unavailable.",
                    "info": "OPENAI_API_KEY not configured; AI explanations unavailable in demo mode.",
                    "sources": [],
                    "tokens_used": 0,
                }
            if self.last_init_error:
                lower_error = self.last_init_error.lower()
                if "insufficient_quota" in lower_error or "quota" in lower_error:
                    return {
                        "response": "[⚠️ OPENAI QUOTA EXCEEDED] OpenAI is configured but the account quota is exceeded; AI explanations unavailable.",
                        "info": "OpenAI quota exceeded; AI explanations unavailable.",
                        "sources": [],
                        "tokens_used": 0,
                    }
                if "model_not_found" in lower_error or "does not exist" in lower_error:
                    return {
                        "response": f"[⚠️ OPENAI MODEL ERROR] The configured model {settings.OPENAI_MODEL} is unavailable; AI explanations unavailable.",
                        "info": f"Configured OpenAI model {settings.OPENAI_MODEL} is unavailable; AI explanations unavailable.",
                        "sources": [],
                        "tokens_used": 0,
                    }
                return {
                    "response": f"[⚠️ OPENAI INITIALIZATION ERROR] OpenAI client initialization failed: {self.last_init_error}",
                    "info": f"OpenAI initialization error: {self.last_init_error}; AI explanations unavailable.",
                    "sources": [],
                    "tokens_used": 0,
                }
            if not self.vectorstore:
                return {
                    "response": "[📤 WAITING FOR DATA] No datasets uploaded yet; AI explanations unavailable until a dataset is uploaded.",
                    "info": "No dataset indexed yet; AI explanations unavailable until a dataset is uploaded.",
                    "sources": [],
                    "tokens_used": 0,
                }
            return {
                "response": "[⚠️ INITIALIZING] RAG chain initializing; AI explanations temporarily unavailable. Try again shortly.",
                "info": "RAG chain initializing; AI explanations temporarily unavailable. Try again shortly.",
                "sources": [],
                "tokens_used": 0,
            }

        try:
            result = self.chain({"question": message})
            sources = list(set(
                doc.metadata.get("source", "unknown")
                for doc in result.get("source_documents", [])
            ))
            return {
                "response": result["answer"],
                "sources": sources,
                "tokens_used": None,
            }
        except Exception as e:
            logger.error(f"Query error: {e}")
            if self.fallback_dataframe is not None or self.fallback_text is not None:
                return self._fallback_answer(message)
            return {
                "response": f"❌ Error processing query: {str(e)}. Please check logs.",
                "sources": [],
                "tokens_used": 0,
            }

    async def llm_query(self, prompt: str) -> Dict[str, Any]:
        """Directly call the LLM (OpenAI) without requiring a FAISS/vectorstore chain.

        Returns a dict matching the same shape used by `query` so callers can handle it.
        """
        # If API key missing, return demo message
        if not OPENAI_API_KEY:
            return {
                "response": "[⚠️ DEMO MODE] OPENAI_API_KEY not configured; AI explanations unavailable.",
                "info": "OPENAI_API_KEY not configured; AI explanations unavailable in demo mode.",
                "sources": [],
                "tokens_used": 0,
            }

        # If we previously recorded an init error, surface it specifically
        if self.last_init_error:
            lower_error = self.last_init_error.lower()
            if "insufficient_quota" in lower_error or "quota" in lower_error:
                return {
                    "response": "[⚠️ OPENAI QUOTA EXCEEDED] OpenAI is configured but the account quota is exceeded; AI explanations unavailable.",
                    "info": "OpenAI quota exceeded; AI explanations unavailable.",
                    "sources": [],
                    "tokens_used": 0,
                }
            return {
                "response": f"[⚠️ OPENAI INITIALIZATION ERROR] OpenAI client initialization failed: {self.last_init_error}",
                "info": f"OpenAI initialization error: {self.last_init_error}; AI explanations unavailable.",
                "sources": [],
                "tokens_used": 0,
            }

        try:
            client = OpenAI(api_key=OPENAI_API_KEY)
            resp = client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=float(settings.OPENAI_TEMPERATURE),
                max_tokens=int(settings.OPENAI_MAX_TOKENS),
            )
            text = None
            if resp and hasattr(resp, "choices") and len(resp.choices) > 0:
                text = getattr(resp.choices[0].message, "content", None) or getattr(resp.choices[0], "text", None)
            return {"response": text or "I couldn't generate a response.", "sources": [], "tokens_used": getattr(resp, "usage", None)}
        except Exception as e:
            # Surface useful OpenAI errors without echoing user prompts
            err = str(e)
            self.last_init_error = err
            lower = err.lower()
            if "quota" in lower or "insufficient_quota" in lower:
                return {
                    "response": "[⚠️ OPENAI QUOTA EXCEEDED] OpenAI is configured but the account quota is exceeded; AI explanations unavailable.",
                    "info": "OpenAI quota exceeded; AI explanations unavailable.",
                    "sources": [],
                    "tokens_used": 0,
                }
            return {
                "response": f"[⚠️ OPENAI ERROR] {err}",
                "info": f"OpenAI error: {err}",
                "sources": [],
                "tokens_used": 0,
            }
