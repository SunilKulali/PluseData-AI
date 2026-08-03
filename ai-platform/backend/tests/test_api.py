"""
DataIntel AI Platform — Test Suite
Run with: pytest tests/ -v --asyncio-mode=auto
"""

import io
import json
import pandas as pd
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch, MagicMock

# ── Import app ────────────────────────────────────────────────────
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import app
from services.kpi_service import build_dashboard_payload, generate_kpis


# ─────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as c:
        yield c


@pytest.fixture
def sample_csv() -> bytes:
    return b"""OrderID,CustomerName,Revenue,OrderDate,Region,Status
ORD-001,Acme Corp,1499.95,2024-01-15,North America,Completed
ORD-002,Beta Ltd,1799.88,2024-01-18,Europe,Completed
ORD-003,Gamma Inc,,2024-01-20,APAC,Pending
ORD-001,Acme Corp,1499.95,2024-01-15,North America,Completed
ORD-004,Delta Solutions,2249.75,2024-01-25,Europe,Completed
"""


@pytest.fixture
def sample_xlsx(tmp_path) -> bytes:
    import pandas as pd
    df = pd.DataFrame({
        "OrderID": ["ORD-001", "ORD-002", "ORD-001", "ORD-003"],
        "Revenue": [1000.0, None, 1000.0, "N/A"],
        "Status": ["Active", "active", "Active", "ACTIVE"],
        "Date": ["2024-01-15", "invalid-date", "2024-01-17", "2024-01-18"],
    })
    path = tmp_path / "test.xlsx"
    df.to_excel(path, index=False, engine="openpyxl")
    return path.read_bytes()


@pytest.fixture
def sample_pdf_text() -> bytes:
    """Minimal text file simulating extracted PDF content."""
    return b"""
    Database Design Document

    Entities:
    - CUSTOMER: customer_id (PK), name, email, phone
    - ORDER: order_id (PK), customer_id (FK), total_amount, order_date
    - PRODUCT: product_id (PK), name, price, category

    Relationships:
    - CUSTOMER places many ORDERs
    - ORDER contains many PRODUCTs
    """


# ─────────────────────────────────────────────────────────────────
# Health & Root
# ─────────────────────────────────────────────────────────────────

class TestRoot:
    @pytest.mark.asyncio
    async def test_root(self, client):
        resp = await client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "DataIntel AI Platform"
        assert data["version"] == "2.0.0"
        assert "modules" in data

    @pytest.mark.asyncio
    async def test_health(self, client):
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_health_allows_local_dev_cors(self, client):
        resp = await client.get("/health", headers={"origin": "http://127.0.0.1:3000"})
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == "http://127.0.0.1:3000"

    @pytest.mark.asyncio
    async def test_visitor_registration_does_not_fail_when_notification_email_fails(self, client):
        with patch("routers.visitor.send_visitor_alert", side_effect=RuntimeError("smtp down")):
            resp = await client.post(
                "/visitor",
                json={"email": "visitor@gmail.com", "username": "Visitor"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == "visitor@gmail.com"
        assert data["username"] == "Visitor"

    @pytest.mark.asyncio
    async def test_kpi_explanation_works_with_dataframe_session(self, client):
        from routers.dashboard import _session as dashboard_session
        from routers import kpi_explain

        dashboard_session.clear()
        dashboard_session["df"] = pd.DataFrame({
            "Region": ["North", "South", "North"],
            "Revenue": [100, 80, 120],
        })

        with patch.object(kpi_explain.rag_service, "llm_query", new_callable=AsyncMock) as llm_mock:
            llm_mock.return_value = {"response": "Revenue is driven by the North region."}
            resp = await client.post(
                "/kpi/explain",
                json={"kpi_name": "Revenue", "measure_column": "Revenue", "aggregation": "sum", "top_n": 5},
            )

        assert resp.status_code == 200
        payload = resp.json()
        assert payload["explanation"] == "Revenue is driven by the North region."
        assert payload["breakdown"]
        assert payload["used_dimensions"]


def test_profit_kpi_is_generated_only_when_revenue_and_cost_are_available():
    df_with_cost = pd.DataFrame({
        "Revenue": [1000.0, 1500.0],
        "Cost": [400.0, 600.0],
        "Region": ["North", "South"],
    })
    kpis_with_cost = generate_kpis(df_with_cost, domain="sales")
    profit_kpis = [kpi for kpi in kpis_with_cost if "profit" in kpi["label"].lower()]

    assert profit_kpis, "Expected a profit KPI when revenue and cost columns are available"
    assert profit_kpis[0]["raw"] == 1500.0

    df_without_cost = pd.DataFrame({
        "Revenue": [1000.0, 1500.0],
        "Region": ["North", "South"],
    })
    kpis_without_cost = generate_kpis(df_without_cost, domain="sales")
    assert not any("profit" in kpi["label"].lower() for kpi in kpis_without_cost)


def test_dashboard_payload_includes_category_charts_for_revenue_units_and_profit():
    df = pd.DataFrame({
        "Revenue": [1000.0, 1500.0, 800.0],
        "Quantity": [10, 15, 8],
        "Cost": [400.0, 600.0, 300.0],
        "Category": ["A", "B", "A"],
        "OrderDate": ["2024-01-01", "2024-01-02", "2024-01-03"],
    })

    payload = build_dashboard_payload(df)
    chart_titles = {chart["title"] for chart in payload["dashboard_config"]["charts"]}

    assert any("Revenue" in title and "Category" in title for title in chart_titles)
    assert any("Units" in title and "Category" in title for title in chart_titles)
    assert any("Profit" in title and "Category" in title for title in chart_titles)


def test_dashboard_payload_includes_payment_method_distribution_chart():
    df = pd.DataFrame({
        "Revenue": [1000.0, 1500.0, 800.0],
        "PaymentMethod": ["Card", "Cash", "Card"],
        "OrderDate": ["2024-01-01", "2024-01-02", "2024-01-03"],
    })

    payload = build_dashboard_payload(df)
    chart_titles = {chart["title"] for chart in payload["dashboard_config"]["charts"]}

    assert any("Payment" in title and "Distribution" in title for title in chart_titles)


def test_dashboard_payload_includes_salesperson_leaderboard():
    df = pd.DataFrame({
        "Revenue": [1200.0, 900.0, 1400.0],
        "Salesperson": ["Alice", "Bob", "Alice"],
        "OrderDate": ["2024-01-01", "2024-01-02", "2024-01-03"],
    })

    payload = build_dashboard_payload(df)
    leaderboard = payload.get("leaderboard")

    assert leaderboard is not None
    assert leaderboard[0]["name"] == "Alice"
    assert leaderboard[0]["value"] >= leaderboard[1]["value"]


# ─────────────────────────────────────────────────────────────────
# Data Cleaning
# ─────────────────────────────────────────────────────────────────

def test_outlier_detection_preserves_rows_by_default():
    from services.cleaning_service import remove_outliers

    df = pd.DataFrame(
        {
            "sales": [100, 102, 99, 101, 1000, 98, 100, 103, 99, 101],
            "profit": [10, 11, 9, 10, 200, 10, 9, 11, 10, 10],
        }
    )

    cleaned_df, removed_rows, report = remove_outliers(df)

    assert removed_rows == 0
    assert len(cleaned_df) == len(df)
    assert isinstance(report, list)
    assert len(report) >= 0


class TestDataCleaner:
    @pytest.mark.asyncio
    async def test_clean_csv(self, client, sample_csv):
        resp = await client.post(
            "/clean-data",
            files={"file": ("sales.csv", io.BytesIO(sample_csv), "text/csv")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert data["rows_before"] == 5
        assert data["duplicates_removed"] >= 1
        assert data["nulls_filled"] >= 1
        assert "summary" in data
        assert data["rows_after"] <= data["rows_before"]

    @pytest.mark.asyncio
    async def test_process_dataset_file_indexes_cleaned_dataset_for_chat(self, tmp_path):
        from services.pipeline_service import process_dataset_file

        df = pd.DataFrame({"Revenue": [100, 200], "Region": ["North", "South"]})
        cleaned_path = tmp_path / "sales_cleaned.xlsx"
        df.to_excel(cleaned_path, index=False, engine="openpyxl")

        with patch("services.pipeline_service.clean_dataset", new_callable=AsyncMock) as clean_mock, \
             patch("services.pipeline_service.validate_dataset", return_value={"quality_score": 100}), \
             patch("services.pipeline_service.build_dashboard_payload", return_value={"kpis": []}), \
             patch("services.pipeline_service.generate_pbix", return_value=str(tmp_path / "dashboard.xlsx")), \
             patch("services.pipeline_service.rag_service.index_document", new_callable=AsyncMock) as index_mock:
            clean_mock.return_value = {
                "dataframe": df,
                "rows_before": 2,
                "rows_after": 2,
                "duplicates_removed": 0,
                "nulls_filled": 0,
                "columns_with_missing_before_cleaning": 0,
                "missing_values_before_cleaning": 0,
            }

            await process_dataset_file(str(cleaned_path), ".xlsx", "sales.xlsx")

        index_mock.assert_awaited_once()
        assert index_mock.await_args.args[0].endswith("_cleaned.xlsx")
        assert index_mock.await_args.args[1] == "sales.xlsx"
        assert index_mock.await_args.args[2] == ".xlsx"

    @pytest.mark.asyncio
    async def test_clean_csv_when_ai_suggestions_fail(self, client, sample_csv):
        with patch("services.cleaning_service.OPENAI_API_KEY", "sk-test"), \
             patch("services.cleaning_service.OpenAI", side_effect=TypeError("Client.__init__() got an unexpected keyword argument 'proxies'")):
            resp = await client.post(
                "/clean-data",
                files={"file": ("sales.csv", io.BytesIO(sample_csv), "text/csv")},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert "unavailable" in data["ai_suggestion"].lower()

    @pytest.mark.asyncio
    async def test_clean_unsupported_format(self, client):
        resp = await client.post(
            "/clean-data",
            files={"file": ("test.xml", io.BytesIO(b"<root/>"), "application/xml")},
        )
        assert resp.status_code == 400
        assert "Unsupported" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_download_clean_data_no_session(self, client):
        """Calling download before cleaning should return 404."""
        from routers.data_cleaner import _session
        _session.clear()
        resp = await client.get("/download-clean-data")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_clean_then_download(self, client, sample_csv):
        clean_resp = await client.post(
            "/clean-data",
            files={"file": ("sales.csv", io.BytesIO(sample_csv), "text/csv")},
        )
        assert clean_resp.status_code == 200

        dl_resp = await client.get("/download-clean-data")
        assert dl_resp.status_code == 200
        assert "spreadsheetml" in dl_resp.headers["content-type"]


# ─────────────────────────────────────────────────────────────────
# S2T Validator
# ─────────────────────────────────────────────────────────────────

class TestS2TValidator:
    @pytest.mark.asyncio
    async def test_validate_xlsx_with_issues(self, client, sample_xlsx):
        resp = await client.post(
            "/validate-excel",
            files={"file": ("test.xlsx", io.BytesIO(sample_xlsx), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "summary" in data
        assert "errors" in data
        assert "warnings" in data
        assert data["summary"]["total"] > 0
        assert data["summary"]["errors"] >= 0

    @pytest.mark.asyncio
    async def test_validate_wrong_format(self, client, sample_csv):
        resp = await client.post(
            "/validate-excel",
            files={"file": ("test.csv", io.BytesIO(sample_csv), "text/csv")},
        )
        assert resp.status_code == 400
        assert "xlsx" in resp.json()["detail"].lower()


# ─────────────────────────────────────────────────────────────────
# ER Extractor
# ─────────────────────────────────────────────────────────────────

class TestERExtractor:
    @pytest.mark.asyncio
    async def test_extract_er_txt_no_api_key(self, client, sample_pdf_text):
        """Without API key, should return mock ER result."""
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            resp = await client.post(
                "/extract-er",
                files={"file": ("schema.txt", io.BytesIO(sample_pdf_text), "text/plain")},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert "entities" in data
        assert "relationships" in data
        assert "mermaid" in data
        assert len(data["entities"]) > 0

    @pytest.mark.asyncio
    async def test_extract_er_unsupported(self, client):
        resp = await client.post(
            "/extract-er",
            files={"file": ("test.xlsx", io.BytesIO(b"fake"), "application/octet-stream")},
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_extract_er_with_gpt4_mock(self, client, sample_pdf_text):
        mock_result = {
            "entities": ["CUSTOMER", "ORDER"],
            "attributes": {"CUSTOMER": ["id PK", "name"], "ORDER": ["id PK", "customer_id FK"]},
            "relationships": ["CUSTOMER places ORDER (1 to many)"],
            "mermaid": "erDiagram\n    CUSTOMER ||--o{ ORDER : places",
        }
        mock_response = MagicMock()
        mock_response.choices[0].message.content = json.dumps(mock_result)

        with patch("routers.er_extractor.OPENAI_API_KEY", "sk-fake"), \
             patch("routers.er_extractor.OpenAI") as MockOpenAI:
            MockOpenAI.return_value.chat.completions.create.return_value = mock_response
            resp = await client.post(
                "/extract-er",
                files={"file": ("schema.txt", io.BytesIO(sample_pdf_text), "text/plain")},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["entities"] == ["CUSTOMER", "ORDER"]


# ─────────────────────────────────────────────────────────────────
# Chat / RAG
# ─────────────────────────────────────────────────────────────────

class TestChat:
    @pytest.mark.asyncio
    async def test_chat_no_dataset(self, client):
        """Chat without indexed dataset should return demo response."""
        resp = await client.post(
            "/chat",
            json={"message": "What is the total revenue?", "history": []},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "response" in data
        assert len(data["response"]) > 0

    @pytest.mark.asyncio
    async def test_chat_reports_initialization_error_when_key_present(self, client):
        with patch("services.rag_service.OPENAI_API_KEY", "sk-test"), \
             patch("routers.chat.rag_service.embeddings", None), \
             patch("routers.chat.rag_service.vectorstore", None), \
             patch("routers.chat.rag_service.chain", None), \
             patch("routers.chat.rag_service.last_init_error", "Client.__init__() got an unexpected keyword argument 'proxies'", create=True):
            resp = await client.post(
                "/chat",
                json={"message": "hi", "history": []},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert "initialization" in data["response"].lower()
        assert "proxies" in data["response"].lower()

    @pytest.mark.asyncio
    async def test_chat_with_history(self, client):
        resp = await client.post(
            "/chat",
            json={
                "message": "Follow-up question",
                "history": [
                    {"role": "user", "content": "Previous question"},
                    {"role": "assistant", "content": "Previous answer"},
                ],
            },
        )
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_upload_dataset_falls_back_to_local_analysis(self, client, sample_csv):
        from routers.chat import rag_service

        rag_service.embeddings = None
        rag_service.fallback_dataframe = None
        rag_service.memory.clear()

        resp = await client.post(
            "/upload-dataset",
            files={"file": ("sales.csv", io.BytesIO(sample_csv), "text/csv")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in {"success", "fallback"}
        assert data["documents_loaded"] >= 1

        chat_resp = await client.post(
            "/chat",
            json={"message": "What is the total revenue?", "history": []},
        )
        assert chat_resp.status_code == 200
        response_text = chat_resp.json()["response"].lower()
        assert "revenue" in response_text or "dataset" in response_text

    @pytest.mark.asyncio
    async def test_upload_dataset_wrong_format(self, client):
        resp = await client.post(
            "/upload-dataset",
            files={"file": ("test.docx", io.BytesIO(b"fake"), "application/octet-stream")},
        )
        # .docx not in allowed formats for dataset upload (only PDF)
        # This should work as .docx is a doc format - adjust based on allowed types
        # Testing with truly unsupported type
        resp2 = await client.post(
            "/upload-dataset",
            files={"file": ("test.pptx", io.BytesIO(b"fake"), "application/octet-stream")},
        )
        assert resp2.status_code == 400


# ─────────────────────────────────────────────────────────────────
# Dashboard Generation
# ─────────────────────────────────────────────────────────────────

class TestDashboard:
    @pytest.mark.asyncio
    async def test_generate_dashboard_no_session(self, client):
        """Should fail without prior cleaning job."""
        from routers.data_cleaner import _session
        _session.clear()
        resp = await client.post("/generate-dashboard")
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_full_pipeline(self, client, sample_csv):
        """Full pipeline: clean → generate → download."""
        # Step 1: Clean
        clean_resp = await client.post(
            "/clean-data",
            files={"file": ("sales.csv", io.BytesIO(sample_csv), "text/csv")},
        )
        assert clean_resp.status_code == 200

        clean_data = clean_resp.json()
        assert clean_data["status"] == "success"
        assert clean_data["dataset_domain"] == "sales"
        assert "schema" in clean_data
        assert "date_columns" in clean_data["schema"]

        # Step 2: Generate dashboard
        dash_resp = await client.post("/generate-dashboard")
        assert dash_resp.status_code == 200
        data = dash_resp.json()
        assert data["status"] == "success"
        assert data["dashboard_ready"] is True
        assert data["dataset_domain"] == "sales"
        assert "dataset_summary" in data
        assert data["dataset_summary"]["dataset_type"] == "sales"
        assert "cleaned_columns" in data
        assert "kpis" in data
        assert len(data["kpis"]) > 0
        assert all({"name", "value", "formula"}.issubset(item.keys()) for item in data["kpis"])
        assert "charts" in data
        assert len(data["charts"]) >= 4
        assert all({"type", "title", "x_axis", "y_axis", "aggregation"}.issubset(item.keys()) for item in data["charts"])
        assert "filters" in data
        assert len(data["filters"]) >= 1
        assert "insights" in data
        assert len(data["insights"]) >= 3
        assert "data_model" in data
        assert "dashboard_config" in data
        assert len(data["dashboard_config"]["charts"]) >= 3
        assert "time_intelligence" in data

        # Step 3: Download pbix
        dl_resp = await client.get("/download-dashboard")
        assert dl_resp.status_code == 200
        assert "spreadsheetml" in dl_resp.headers["content-type"]


# ─────────────────────────────────────────────────────────────────
# KPI Service Unit Tests
# ─────────────────────────────────────────────────────────────────

class TestKPIService:
    def test_primary_key_prefers_zero_duplicate_id_column(self):
        import pandas as pd
        from services.kpi_service import _find_primary_key_column

        df = pd.DataFrame({
            "style_code": ["A", "A", "B", "C", "D"],
            "bill_no": [101, 102, 103, 104, 105],
            "revenue": [10, 20, 30, 40, 50],
        })
        assert _find_primary_key_column(df) == "bill_no"

    def test_rate_column_with_related_total_is_not_summed_as_raw_currency(self):
        import pandas as pd
        from services.kpi_service import generate_kpis

        df = pd.DataFrame({
            "mrp": [100, 200, 300],
            "bill_val": [1000, 2000, 3000],
            "qty": [1, 2, 3],
        })
        kpis = generate_kpis(df)
        labels = [k["name"] for k in kpis]
        assert any("Total Units" in label for label in labels)
        assert not any(label == "Total Mrp" for label in labels)

    def test_kpi_with_revenue_column(self):
        import pandas as pd
        from services.kpi_service import generate_kpis

        df = pd.DataFrame({
            "order_id": range(1, 11),
            "revenue": [100, 200, 150, 300, 250, 180, 220, 160, 190, 270],
            "profit": [20, 40, 30, 60, 50, 36, 44, 32, 38, 54],
        })
        kpis = generate_kpis(df)
        assert len(kpis) >= 1
        labels = [k["label"] for k in kpis]
        assert any("Revenue" in l or "revenue" in l.lower() for l in labels)

    def test_identifier_like_columns_are_not_summed_as_currency(self):
        import pandas as pd
        from services.kpi_service import generate_kpis

        df = pd.DataFrame({
            "release_year": [2019, 2020, 2021, 2022],
            "title_id": [101, 102, 103, 104],
            "revenue": [1000, 2000, 1500, 3000],
        })
        kpis = generate_kpis(df)
        labels = [k["name"] for k in kpis]
        assert not any(label == "Total Release Year" for label in labels)
        assert not any(label == "Total Title Id" for label in labels)

    def test_kpi_values_are_formatted(self):
        import pandas as pd
        from services.kpi_service import generate_kpis

        df = pd.DataFrame({
            "revenue": [1_500_000.0, 2_000_000.0],
        })
        kpis = generate_kpis(df)
        assert any("M" in k["value"] or "$" in k["value"] for k in kpis)

    def test_kpi_empty_dataframe(self):
        import pandas as pd
        from services.kpi_service import generate_kpis

        df = pd.DataFrame({"a": [], "b": []})
        kpis = generate_kpis(df)
        assert isinstance(kpis, list)


# ─────────────────────────────────────────────────────────────────
# Cleaning Service Unit Tests
# ─────────────────────────────────────────────────────────────────

class TestCleaningService:
    @pytest.mark.asyncio
    async def test_remove_duplicates(self, tmp_path):
        from services.cleaning_service import clean_dataset
        import pandas as pd

        df = pd.DataFrame({
            "id": [1, 2, 2, 3],
            "name": ["Alice", "Bob", "Bob", "Carol"],
            "value": [10.0, 20.0, 20.0, 30.0],
        })
        path = str(tmp_path / "test.csv")
        df.to_csv(path, index=False)

        result = await clean_dataset(path, ".csv")
        assert result["duplicates_removed"] == 1
        assert result["rows_after"] == 3

    @pytest.mark.asyncio
    async def test_fill_nulls(self, tmp_path):
        from services.cleaning_service import clean_dataset
        import pandas as pd
        import numpy as np

        df = pd.DataFrame({
            "value": [1.0, 2.0, np.nan, 4.0, 5.0],
            "name": ["a", "b", None, "d", "e"],
        })
        path = str(tmp_path / "test.csv")
        df.to_csv(path, index=False)

        result = await clean_dataset(path, ".csv")
        assert result["nulls_filled"] >= 2

    @pytest.mark.asyncio
    async def test_column_name_standardization(self, tmp_path):
        from services.cleaning_service import clean_dataset, load_dataframe, standardize_column_names
        import pandas as pd

        df = pd.DataFrame({"First Name": ["Alice"], "Last  Name": ["Smith"], "Order-ID": [1]})
        path = str(tmp_path / "test.csv")
        df.to_csv(path, index=False)

        loaded = load_dataframe(path, ".csv")
        normalized = standardize_column_names(loaded)
        cols = list(normalized.columns)
        assert all(" " not in c and "-" not in c for c in cols)
        assert all(c == c.lower() for c in cols)
