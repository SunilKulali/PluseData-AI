"""
ER Extractor Router
POST /extract-er
Extracts entities, attributes, relationships from PDF/DOCX/TXT
Returns Mermaid ER diagram and structured data
"""

from fastapi import APIRouter, UploadFile, File, HTTPException
import os, tempfile, logging, re
from typing import Dict, Any

from openai import OpenAI
import docx
from PyPDF2 import PdfReader

logger = logging.getLogger(__name__)
router = APIRouter()
from config import settings

OPENAI_API_KEY = settings.OPENAI_API_KEY


def _extract_text(path: str, ext: str) -> str:
    if ext == ".pdf":
        reader = PdfReader(path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    elif ext == ".docx":
        doc = docx.Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    elif ext == ".txt":
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    raise ValueError(f"Unsupported: {ext}")


ER_PROMPT = """Analyze this document and extract a complete Entity-Relationship model.

Return a JSON object with this exact structure:
{
  "entities": ["ENTITY1", "ENTITY2"],
  "attributes": {
    "ENTITY1": ["attr1 (PK)", "attr2", "attr3 (FK)"],
    "ENTITY2": ["attr1 (PK)", "attr2"]
  },
  "relationships": [
    "ENTITY1 verb ENTITY2 (cardinality)"
  ],
  "mermaid": "erDiagram\\n    ..."
}

Rules:
- Identify ALL entities (nouns that are data objects)
- Mark primary keys with (PK), foreign keys with (FK)
- Use proper Mermaid erDiagram syntax
- Infer relationships from context
- Return ONLY valid JSON, no markdown

Document:
"""


def _mock_er_result() -> Dict:
    return {
        "entities": ["CUSTOMER", "ORDER", "PRODUCT", "CATEGORY"],
        "attributes": {
            "CUSTOMER": ["customer_id (PK)", "name", "email", "phone", "region"],
            "ORDER": ["order_id (PK)", "customer_id (FK)", "product_id (FK)", "order_date", "total_amount", "status"],
            "PRODUCT": ["product_id (PK)", "product_name", "category_id (FK)", "unit_price", "stock_qty"],
            "CATEGORY": ["category_id (PK)", "category_name", "description"],
        },
        "relationships": [
            "CUSTOMER places ORDER (1 to many)",
            "ORDER contains PRODUCT (many to 1)",
            "PRODUCT belongs to CATEGORY (many to 1)",
        ],
        "mermaid": """erDiagram
    CUSTOMER {
        int customer_id PK
        string name
        string email
        string phone
        string region
    }
    ORDER {
        int order_id PK
        int customer_id FK
        int product_id FK
        date order_date
        float total_amount
        string status
    }
    PRODUCT {
        int product_id PK
        string product_name
        int category_id FK
        float unit_price
        int stock_qty
    }
    CATEGORY {
        int category_id PK
        string category_name
        string description
    }
    CUSTOMER ||--o{ ORDER : "places"
    ORDER }o--|| PRODUCT : "contains"
    PRODUCT }o--|| CATEGORY : "belongs to\"""",
    }


@router.post("/extract-er", summary="Extract ER diagram from document")
async def extract_er(file: UploadFile = File(...)):
    allowed = {".pdf", ".docx", ".txt"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(400, f"Unsupported: {ext}. Allowed: {allowed}")

    content = await file.read()
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        text = _extract_text(tmp_path, ext)
        os.unlink(tmp_path)

        if not OPENAI_API_KEY:
            logger.warning("No OPENAI_API_KEY — returning mock ER result")
            return _mock_er_result()

        client = OpenAI(api_key=OPENAI_API_KEY)
        truncated = text[:8000]  # Stay within token limits
        resp = client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": "You are a senior database architect. Always return valid JSON only."},
                {"role": "user", "content": ER_PROMPT + truncated},
            ],
            max_tokens=2000,
            temperature=0.1,
        )

        import json
        raw = resp.choices[0].message.content.strip()
        raw = re.sub(r"^```json\s*|```$", "", raw, flags=re.MULTILINE).strip()
        result = json.loads(raw)
        return result

    except Exception as e:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        logger.error(f"ER extraction failed: {e}")
        # Return mock on error
        return _mock_er_result()
