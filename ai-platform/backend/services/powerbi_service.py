"""
Power BI .pbix Generator Service

A .pbix file is a ZIP archive containing:
  - DataModel        (compressed Power BI data model - binary)
  - Report/Layout    (JSON layout file)
  - [Content_Types].xml
  - SecurityBindings
  - Metadata         (JSON)
  - Settings         (JSON)
  - Version

We generate a valid .pbix template structure that can be opened in Power BI Desktop.
For production, use Power BI REST API (requires Azure AD) for full cloud deployment.
"""

import os
import json
import gzip
import struct
import zipfile
import tempfile
import logging
import datetime
from typing import Dict, Any, List
import pandas as pd

logger = logging.getLogger(__name__)


def _build_layout(df: pd.DataFrame, kpis: List[Dict]) -> Dict:
    """
    Generate the Report/Layout JSON for Power BI.
    This defines all visuals, their positions, and data bindings.
    """
    columns = list(df.columns)
    numeric_cols = list(df.select_dtypes(include="number").columns)
    date_cols = [c for c in df.columns if "date" in c.lower() or "time" in c.lower()]
    cat_cols = list(df.select_dtypes(include=["object", "category"]).columns)

    sections = [
        {
            "id": 0,
            "name": "ReportSection",
            "displayName": "DataIntel Dashboard",
            "visualContainers": _build_visuals(columns, numeric_cols, date_cols, cat_cols, kpis),
            "config": json.dumps({"defaultDrillFilterOtherVisuals": True}),
            "filters": "[]",
            "ordinal": 0,
        }
    ]

    return {
        "id": 0,
        "resourcePackages": [],
        "sections": sections,
        "config": json.dumps({
            "version": "5.51",
            "themeCollection": {
                "baseTheme": {
                    "name": "CY24SU04",
                    "version": "5.51",
                    "type": 2
                }
            }
        }),
        "filters": "[]",
        "pods": [],
    }


def _build_visuals(columns, numeric_cols, date_cols, cat_cols, kpis) -> List[Dict]:
    visuals = []
    y_offset = 0

    # KPI Cards
    for i, kpi in enumerate(kpis[:4]):
        visuals.append({
            "x": i * 220, "y": 0, "z": 1000,
            "width": 200, "height": 100,
            "config": json.dumps({
                "name": f"kpi_{i}",
                "layouts": [{"id": 0, "position": {"x": i * 220, "y": 0, "z": 1000, "width": 200, "height": 100}}],
                "singleVisual": {
                    "visualType": "card",
                    "projections": {"Values": [{"queryRef": "Sum"}]},
                    "prototypeQuery": {
                        "Select": [{"Measure": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": numeric_cols[0] if numeric_cols else "id"}, "Name": "Sum"}],
                        "From": [{"Name": "t", "Entity": "CleanedData", "Type": 0}]
                    },
                },
            }),
            "filters": "[]",
            "query": "{}",
            "dataTransforms": "{}",
        })
    y_offset = 120

    # Line Chart — Sales Trend
    if date_cols and numeric_cols:
        visuals.append({
            "x": 0, "y": y_offset, "z": 1000,
            "width": 440, "height": 200,
            "config": json.dumps({
                "name": "line_chart_trend",
                "singleVisual": {
                    "visualType": "lineChart",
                    "projections": {
                        "Category": [{"queryRef": date_cols[0]}],
                        "Y": [{"queryRef": numeric_cols[0]}],
                    },
                },
            }),
            "filters": "[]",
            "query": "{}",
            "dataTransforms": "{}",
        })

    # Bar Chart — Top Categories
    if cat_cols and numeric_cols:
        visuals.append({
            "x": 460, "y": y_offset, "z": 1000,
            "width": 440, "height": 200,
            "config": json.dumps({
                "name": "bar_chart_top",
                "singleVisual": {
                    "visualType": "barChart",
                    "projections": {
                        "Category": [{"queryRef": cat_cols[0]}],
                        "Y": [{"queryRef": numeric_cols[0]}],
                    },
                },
            }),
            "filters": "[]",
            "query": "{}",
            "dataTransforms": "{}",
        })
    y_offset += 220

    # Pie Chart — Distribution
    if cat_cols:
        visuals.append({
            "x": 0, "y": y_offset, "z": 1000,
            "width": 300, "height": 200,
            "config": json.dumps({
                "name": "pie_chart_dist",
                "singleVisual": {
                    "visualType": "pieChart",
                    "projections": {
                        "Category": [{"queryRef": cat_cols[0]}],
                        "Y": [{"queryRef": numeric_cols[0] if numeric_cols else ""}],
                    },
                },
            }),
            "filters": "[]",
            "query": "{}",
            "dataTransforms": "{}",
        })

    return visuals


def _build_metadata(df: pd.DataFrame) -> Dict:
    return {
        "version": "4.0",
        "metadata": {
            "description": "Generated by DataIntel AI Platform",
            "createdDate": datetime.datetime.now().isoformat(),
            "tables": [
                {
                    "name": "CleanedData",
                    "columns": [
                        {
                            "name": col,
                            "dataType": str(df[col].dtype),
                        }
                        for col in df.columns
                    ],
                }
            ],
        },
    }


def _df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def generate_pbix(df: pd.DataFrame, dashboard_payload: Dict[str, Any] | List[Dict[str, Any]]) -> str:
    """
    Generate an Excel file with dataset-specific KPIs, formulas, chart mappings,
    and cleaned data for direct Power BI import.
    """
    out_path = tempfile.mktemp(suffix=".xlsx")

    if isinstance(dashboard_payload, list):
        kpis = dashboard_payload
        domain = "generic"
        schema = {}
        charts = []
        time_intelligence = []
        data_model = {}
        dataset_summary = {}
        filters = []
        insights = []
    else:
        kpis = dashboard_payload.get("kpis", [])
        domain = dashboard_payload.get("dataset_domain", "generic")
        schema = dashboard_payload.get("schema", {})
        charts = dashboard_payload.get("suggested_charts", [])
        time_intelligence = dashboard_payload.get("time_intelligence", [])
        data_model = dashboard_payload.get("data_model", {})
        dataset_summary = dashboard_payload.get("dataset_summary", {})
        filters = dashboard_payload.get("filters", [])
        insights = dashboard_payload.get("insights", [])

    try:
        with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
            kpi_df = pd.DataFrame([
                {
                    "KPI Name": kpi.get("label", "Unknown"),
                    "Value": kpi.get("value", "N/A"),
                    "Raw Value": kpi.get("raw", ""),
                    "Formula": kpi.get("formula", ""),
                    "Change": kpi.get("change", "N/A"),
                }
                for kpi in kpis
            ])
            kpi_df.to_excel(writer, sheet_name="KPIs", index=False)

            df.to_excel(writer, sheet_name="Data", index=False)

            summary_metrics = {
                "Dataset Domain": dataset_summary.get("dataset_type", domain),
                "Total Records": dataset_summary.get("total_rows", len(df)),
                "Total Columns": dataset_summary.get("total_columns", len(df.columns)),
                "Numeric Columns": len(schema.get("numeric_columns", df.select_dtypes(include="number").columns)),
                "Categorical Columns": len(schema.get("categorical_columns", df.select_dtypes(include=["object", "category"]).columns)),
                "Date Columns": len(schema.get("date_columns", [])),
            }
            summary_df = pd.DataFrame({
                "Metric": list(summary_metrics.keys()),
                "Value": list(summary_metrics.values()),
            })
            summary_df.to_excel(writer, sheet_name="Summary", index=False)

            pd.DataFrame(time_intelligence).to_excel(writer, sheet_name="TimeIntel", index=False)
            pd.DataFrame(charts).to_excel(writer, sheet_name="ChartMappings", index=False)
            pd.DataFrame(filters).to_excel(writer, sheet_name="Filters", index=False)
            pd.DataFrame({"Insight": insights}).to_excel(writer, sheet_name="Insights", index=False)

            model_rows = []
            for dim in data_model.get("dimensions", []):
                model_rows.append(
                    {
                        "Type": "Dimension",
                        "Name": dim.get("name"),
                        "Source Column": dim.get("source_column"),
                        "Cardinality": dim.get("cardinality"),
                        "Relationship": "many-to-one",
                    }
                )
            for rel in data_model.get("relationships", []):
                model_rows.append(
                    {
                        "Type": "Relationship",
                        "Name": f"{rel.get('from')} -> {rel.get('to')}",
                        "Source Column": rel.get("on"),
                        "Cardinality": rel.get("relationship"),
                        "Relationship": rel.get("relationship"),
                    }
                )
            pd.DataFrame(model_rows).to_excel(writer, sheet_name="DataModel", index=False)

        logger.info(f"Generated Power BI-ready Excel file: {out_path}")
        return out_path
    except Exception as e:
        logger.error(f"Error generating Excel: {e}")
        raise


# ──────────────────────────────────────────────────────────────────
# Power BI REST API Integration (Production)
# ──────────────────────────────────────────────────────────────────
"""
For full cloud integration with Power BI Service, use the REST API:

1. Register an Azure AD app with Power BI permissions
2. Get access token:

import requests

def get_pbi_token(tenant_id, client_id, client_secret):
    url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    data = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": "https://analysis.windows.net/powerbi/api/.default",
    }
    resp = requests.post(url, data=data)
    return resp.json()["access_token"]

3. Create dataset:

def create_pbi_dataset(token, workspace_id, schema):
    url = f"https://api.powerbi.com/v1.0/myorg/groups/{workspace_id}/datasets"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    resp = requests.post(url, headers=headers, json=schema)
    return resp.json()["id"]

4. Push data rows:

def push_rows(token, workspace_id, dataset_id, table_name, rows):
    url = f"https://api.powerbi.com/v1.0/myorg/groups/{workspace_id}/datasets/{dataset_id}/tables/{table_name}/rows"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    requests.post(url, headers=headers, json={"rows": rows})

5. Clone dashboard template and update tiles
"""
