# PulseData AI

### Grounded Insights. Zero Hallucinations.

An AI-powered data intelligence platform that automatically cleans, validates, and analyzes your datasets — then lets you chat with your data using a GPT-4 + FAISS Retrieval-Augmented Generation (RAG) engine, so every answer is grounded in your actual data with zero hallucinations.

---

## ✨ Features

| Module | Description |
|---|---|
| **Pulse** | Quick overview snapshot of your uploaded dataset — rows, columns, detected domain, dimensions & measures |
| **Quick Start** | One-click automated pipeline: Upload → Validate → Clean → Generate Dashboard |
| **Ask Anything** | GPT-4 + LangChain + FAISS RAG chatbot — ask natural language questions and get answers grounded strictly in your uploaded data |
| **Link Finder** | Automatically detects entity relationships and join keys across datasets |
| **Data Checker** | Validates schema consistency, flags missing values, duplicates, and data quality issues |
| **Polish & Dashboard** | Auto-cleans raw data and generates a professional, interactive BI dashboard |

---

## 🛠️ Tech Stack

**Backend:** Python, FastAPI, LangChain, FAISS, OpenAI GPT-4o-mini, MySQL
**Frontend:** React / Next.js *(update if different)*
**Infra:** Docker, Alembic (migrations)
**AI/ML:** Retrieval-Augmented Generation (RAG), vector embeddings, text-to-SQL/pandas query generation

---

## 🚀 Getting Started

### Prerequisites
- Python 3.10+
- Node.js 18+
- MySQL 8.0+
- OpenAI API key

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/SunilKulali/PluseData-AI.git
cd PluseData-AI
```

2. **Backend setup**
```bash
cd ai-platform/backend
python -m venv venv
source venv/bin/activate   # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

3. **Configure environment variables**
```bash
cp .env.example .env
```
Then open `.env` and fill in your actual values (OpenAI API key, database credentials, etc.)

4. **Set up the database**
```bash
alembic upgrade head
```

5. **Run the backend server**
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

6. **Frontend setup** (in a new terminal)
```bash
cd ai-platform/frontend
npm install
npm run dev
```

7. **Open the app**
---

## 📁 Project Structure

---

## 🔒 Environment Variables

See `ai-platform/backend/.env.example` for the full list of required configuration values, including:
- OpenAI API key & model settings
- MySQL database connection
- FAISS vector index path
- File upload/storage settings
- Optional Power BI REST API integration
- Server & security settings

**Never commit your actual `.env` file** — only `.env.example` with placeholder values should be pushed.

---

## 🧠 How It Works

1. **Upload** — drop in a CSV, Excel, JSON, PDF, or TXT dataset
2. **Validate** — the system checks schema consistency and data quality
3. **Clean** — missing values, duplicates, and outliers are automatically handled
4. **Index** — cleaned data is embedded and indexed into a FAISS vector store
5. **Chat** — ask questions in plain English via "Ask Anything," and get answers grounded strictly in your data — no hallucinations

---

## 📊 Roadmap

- [ ] Natural language → SQL/Pandas query execution mode
- [ ] Auto-generated insights panel (trend detection, outlier flags)
- [ ] Multi-dataset join support with auto-detected relationship keys
- [ ] Data drift detection between dataset versions
- [ ] Export dashboards as PDF/PowerBI-ready files

---

## 👤 Author

**Sunil Kulali**
B.E. Computer Science & Engineering
[GitHub](https://github.com/SunilKulali)

---

## 📄 License

This project is open source and available under the [MIT License](LICENSE).
