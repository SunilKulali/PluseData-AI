# ============================================================
# DataIntel AI Platform — Makefile
# Usage: make <target>
# ============================================================

.PHONY: help install dev test lint clean docker-up docker-down migrate seed

help:
	@echo ""
	@echo "DataIntel AI Platform"
	@echo "────────────────────────────────────────────"
	@echo "  make install       Install all dependencies"
	@echo "  make dev           Start backend + frontend (dev)"
	@echo "  make backend       Start FastAPI backend only"
	@echo "  make frontend      Start React frontend only"
	@echo "  make test          Run backend test suite"
	@echo "  make lint          Run linters"
	@echo "  make migrate       Run database migrations"
	@echo "  make seed          Load sample data"
	@echo "  make docker-up     Start full stack via Docker"
	@echo "  make docker-down   Stop Docker services"
	@echo "  make clean         Remove build artifacts"
	@echo ""

# ── Installation ──────────────────────────────────────────────────
install:
	@echo "Installing backend dependencies..."
	cd backend && python -m venv venv && . venv/bin/activate && pip install -r requirements.txt
	@echo "Installing frontend dependencies..."
	cd frontend && npm install
	@echo "✓ All dependencies installed"

# ── Development ───────────────────────────────────────────────────
dev:
	@echo "Starting DataIntel platform in development mode..."
	@make -j2 backend frontend

backend:
	cd backend && . venv/bin/activate && uvicorn main:app --host 0.0.0.0 --port 8000 --reload

frontend:
	cd frontend && npm run dev

# ── Testing ───────────────────────────────────────────────────────
test:
	cd backend && . venv/bin/activate && pytest tests/ -v --tb=short

test-coverage:
	cd backend && . venv/bin/activate && pytest tests/ -v --cov=. --cov-report=html --cov-report=term-missing
	@echo "Coverage report: backend/htmlcov/index.html"

# ── Linting ───────────────────────────────────────────────────────
lint:
	cd backend && . venv/bin/activate && \
		python -m flake8 . --max-line-length=120 --exclude=venv,alembic && \
		python -m mypy . --ignore-missing-imports --exclude venv
	cd frontend && npm run lint

# ── Database ──────────────────────────────────────────────────────
migrate:
	cd backend && . venv/bin/activate && alembic upgrade head
	@echo "✓ Database migrations applied"

migrate-new:
	cd backend && . venv/bin/activate && alembic revision --autogenerate -m "$(MSG)"

migrate-down:
	cd backend && . venv/bin/activate && alembic downgrade -1

seed:
	@echo "Loading sample data..."
	curl -s -X POST http://localhost:8000/upload-dataset \
		-F "file=@sample_data/sales_data_sample.csv" | python3 -m json.tool
	@echo "✓ Sample data indexed into FAISS"

# ── Docker ────────────────────────────────────────────────────────
docker-up:
	docker-compose up --build -d
	@echo "✓ Platform running at http://localhost:3000"
	@echo "  API docs at http://localhost:8000/docs"

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f backend

docker-ps:
	docker-compose ps

# ── Build ─────────────────────────────────────────────────────────
build-frontend:
	cd frontend && npm run build
	@echo "✓ Frontend built to frontend/dist/"

# ── Cleanup ───────────────────────────────────────────────────────
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	rm -rf backend/htmlcov backend/.coverage
	rm -rf frontend/dist frontend/node_modules/.cache
	rm -rf backend/uploads/* backend/outputs/*
	@echo "✓ Cleaned build artifacts"

# ── Environment check ─────────────────────────────────────────────
check-env:
	@echo "Checking environment..."
	@python3 --version
	@node --version
	@docker --version 2>/dev/null || echo "Docker: not installed"
	@echo ""
	@echo "Backend env:"
	@[ -f backend/.env ] && echo "  .env: ✓ found" || echo "  .env: ✗ missing (copy from .env.example)"
	@[ -n "$$OPENAI_API_KEY" ] && echo "  OPENAI_API_KEY: ✓ set" || echo "  OPENAI_API_KEY: ✗ not set"
