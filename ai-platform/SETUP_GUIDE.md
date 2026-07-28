# DataIntel AI Platform — Complete Setup Guide

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                     DataIntel AI Platform                        │
├─────────────────┬───────────────────────┬───────────────────────┤
│   React Frontend│   FastAPI Backend      │   Data Layer           │
│   (Port 3000)   │   (Port 8000)          │                        │
│                 │                        │   PostgreSQL :5432     │
│   - Dashboard   │   - /chat              │   FAISS Index (local)  │
│   - Ask CDF     │   - /upload-dataset    │   File Storage         │
│   - ER Extract  │   - /clean-data        │                        │
│   - S2T Valid   │   - /validate-excel    │   OpenAI GPT-4 API     │
│   - BI Cleaner  │   - /extract-er        │   (external)           │
│                 │   - /generate-dashboard│                        │
│                 │   - /download-*        │   Power BI REST API    │
│                 │                        │   (optional)           │
└─────────────────┴───────────────────────┴───────────────────────┘
```

---

## Prerequisites

| Tool        | Version  | Notes                          |
|-------------|----------|--------------------------------|
| Python      | 3.11+    | Required for backend           |
| Node.js     | 20+      | Required for frontend          |
| PostgreSQL  | 15+      | Or use Docker                  |
| Docker      | 24+      | Optional (recommended)         |
| OpenAI Key  | -        | For GPT-4 + embeddings         |

---

## Option A — Docker Compose (Recommended)

### 1. Clone and configure

```bash
git clone <repo-url> dataintel
cd dataintel

# Set your OpenAI API key
echo "OPENAI_API_KEY=sk-your-key-here" > .env
```

### 2. Start all services

```bash
docker-compose up --build -d
```

### 3. Verify

```
Frontend:  http://localhost:3000
Backend:   http://localhost:8000
API Docs:  http://localhost:8000/docs
```

---

## Option B — Manual Setup

### Step 1 — PostgreSQL

```bash
# macOS
brew install postgresql@16
brew services start postgresql@16

# Ubuntu
sudo apt install postgresql-16
sudo systemctl start postgresql

# Create database
psql -U postgres -c "CREATE DATABASE dataintel;"
psql -U postgres -d dataintel -f database/schema.sql
```

### Step 2 — Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env — add your OPENAI_API_KEY and DATABASE_URL

# Start server
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

**Backend runs at:** http://localhost:8000
**API Documentation:** http://localhost:8000/docs

### Step 3 — Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

**Frontend runs at:** http://localhost:3000

---

## Environment Variables Reference

### Required

```env
OPENAI_API_KEY=sk-...          # Your OpenAI API key
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/dataintel
```

### Optional — Power BI Cloud Integration

```env
PBI_TENANT_ID=...              # Azure AD Tenant ID
PBI_CLIENT_ID=...              # Azure AD App Client ID
PBI_CLIENT_SECRET=...          # Azure AD App Secret
PBI_WORKSPACE_ID=...           # Power BI Workspace (Group) ID
```

To enable Power BI REST API:
1. Register an app in Azure AD → API Permissions → Power BI Service
2. Grant "Dataset.ReadWrite.All" and "Report.ReadWrite.All"
3. Set credentials in .env
4. The /generate-dashboard endpoint will push data + create reports via REST API

---

## API Reference

### POST /upload-dataset
Upload and index a dataset into FAISS.
- Body: `multipart/form-data` — `file` (CSV/Excel/JSON/TXT/PDF)
- Returns: `{ status, filename, chunks_indexed }`

### POST /chat
RAG-powered Q&A against indexed dataset.
- Body: `{ message: string, history: [] }`
- Returns: `{ response, sources, tokens_used }`

### POST /clean-data
Auto-clean an uploaded dataset.
- Body: `multipart/form-data` — `file` (CSV/Excel/JSON/TXT)
- Returns: cleaning statistics + AI suggestions

### GET /download-clean-data
Download the cleaned dataset as `.xlsx`.

### POST /generate-dashboard
Generate KPIs and Power BI dashboard from last cleaned dataset.
- Returns: `{ kpis: [], dashboard_ready: bool }`

### GET /download-dashboard
Download the generated `.pbix` file.

### POST /validate-excel
Validate an Excel file for S2T compliance.
- Body: `multipart/form-data` — `file` (.xlsx only)
- Returns: errors, warnings, valid count, AI suggestions

### POST /extract-er
Extract ER diagram from a document.
- Body: `multipart/form-data` — `file` (PDF/DOCX/TXT)
- Returns: entities, attributes, relationships, Mermaid diagram

---

## Data Pipeline Flow

```
User uploads file (CSV/Excel/JSON/TXT)
        │
        ▼
POST /upload-dataset  ──► FAISS Indexing (LangChain + OpenAI Embeddings)
POST /clean-data      ──► Auto Cleaning Engine (pandas + scipy)
        │
        ├── Deduplication
        ├── Null handling (mean/median/mode)
        ├── Type inference & fixing
        ├── Text normalization
        ├── Outlier removal (IQR × 3)
        └── Column name standardization
        │
        ▼
POST /generate-dashboard
        │
        ├── KPI Detection (revenue, orders, margin, AOV, growth)
        └── Power BI .pbix Generation (ZIP structure)
        │
        ▼
GET /download-clean-data  ──► cleaned_dataset.xlsx
GET /download-dashboard   ──► dataintel_dashboard.pbix
```

---

## Project Structure

```
ai-platform/
├── docker-compose.yml
├── .env.example
│
├── backend/
│   ├── main.py                    # FastAPI app + CORS
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── .env.example
│   │
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── chat.py                # POST /chat, POST /upload-dataset
│   │   ├── data_cleaner.py        # POST /clean-data, GET /download-clean-data
│   │   ├── dashboard.py           # POST /generate-dashboard, GET /download-dashboard
│   │   ├── er_extractor.py        # POST /extract-er
│   │   └── s2t_validator.py       # POST /validate-excel
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── rag_service.py         # LangChain + FAISS + GPT-4
│   │   ├── cleaning_service.py    # Auto data cleaning pipeline
│   │   ├── kpi_service.py         # Business KPI computation
│   │   └── powerbi_service.py     # .pbix generation + REST API
│   │
│   └── database/
│       ├── __init__.py
│       ├── db.py                  # SQLAlchemy async engine
│       └── models.py              # ORM models
│
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── Dockerfile
│   │
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── index.css
│       │
│       ├── components/
│       │   └── Sidebar.jsx
│       │
│       └── pages/
│           ├── Dashboard.jsx      # Overview with stats
│           ├── AskCDF.jsx         # RAG chatbot UI
│           ├── ERExtractor.jsx    # ER diagram page
│           ├── S2TValidator.jsx   # Excel validator page
│           └── DataCleaner.jsx    # Cleaner + BI dashboard page
│
├── database/
│   └── schema.sql                 # PostgreSQL schema
│
└── sample_data/
    └── sales_data_sample.csv      # Test dataset (40 rows, 14 cols)
```

---

## Testing the Platform

### Quick test with sample data

```bash
# 1. Start backend
cd backend && uvicorn main:app --reload

# 2. Upload and clean sample data
curl -X POST http://localhost:8000/clean-data \
  -F "file=@../sample_data/sales_data_sample.csv"

# 3. Generate dashboard
curl -X POST http://localhost:8000/generate-dashboard

# 4. Download cleaned data
curl http://localhost:8000/download-clean-data -o cleaned.xlsx

# 5. Download Power BI dashboard
curl http://localhost:8000/download-dashboard -o dashboard.pbix

# 6. Chat with data (first index it)
curl -X POST http://localhost:8000/upload-dataset \
  -F "file=@../sample_data/sales_data_sample.csv"

curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is the total revenue by region?", "history": []}'
```

---

## Production Deployment Checklist

- [ ] Set strong `SECRET_KEY` in .env
- [ ] Use `postgresql+asyncpg://` connection with SSL
- [ ] Configure CORS origins to your domain only
- [ ] Set up Nginx reverse proxy with SSL/TLS
- [ ] Replace in-memory `_session` dict with Redis
- [ ] Configure FAISS index persistence (S3 or mounted volume)
- [ ] Set up file upload size limits (default: 100MB)
- [ ] Enable Azure AD for Power BI REST API integration
- [ ] Configure log aggregation (ELK or Datadog)
- [ ] Set up database backups

---

## Troubleshooting

**Backend won't start:**
```bash
# Check Python version
python --version  # Must be 3.11+

# Check all packages installed
pip list | grep -E "fastapi|langchain|faiss|openai"
```

**FAISS IndexError:**
```bash
# Delete stale index and re-index
rm -rf backend/faiss_index/
# Then upload dataset again via /upload-dataset
```

**OpenAI 401 error:**
```bash
# Verify your key
export OPENAI_API_KEY=sk-your-key
python -c "from openai import OpenAI; c=OpenAI(); print(c.models.list())"
```

**Power BI .pbix won't open:**
- Ensure Power BI Desktop version ≥ 2.130
- The generated .pbix contains a data snapshot — refresh data source in PBI Desktop
- For live connection, configure Power BI REST API credentials in .env

---

*DataIntel AI Platform v2.0 — Built with FastAPI, React, LangChain, FAISS, GPT-4*
