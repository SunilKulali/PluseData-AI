from __future__ import annotations

import logging
from typing import Any, Dict

import pandas as pd

from services.cleaning_service import clean_dataset
from services.kpi_service import build_dashboard_payload
from services.powerbi_service import generate_pbix
from services.rag_service import RAGService
from services.validation_service import validate_dataset

logger = logging.getLogger(__name__)

rag_service = RAGService()


def enrich_validation_stats(validation_stats: Dict[str, Any], clean_result: Dict[str, Any]) -> Dict[str, Any]:
    """Add cleaning-context metrics to the validation payload for the frontend confidence summary."""
    enriched = dict(validation_stats)
    rows_before = clean_result.get("rows_before")
    rows_after = clean_result.get("rows_after")

    if rows_before is not None and rows_after is not None:
        enriched["rows_before"] = rows_before
        enriched["rows_after"] = rows_after

    enriched["duplicates_removed"] = clean_result.get("duplicates_removed", 0)
    enriched["nulls_filled"] = clean_result.get("nulls_filled", 0)
    enriched["columns_with_missing_before_cleaning"] = clean_result.get("columns_with_missing_before_cleaning", 0)
    enriched["missing_values_before_cleaning"] = clean_result.get("missing_values_before_cleaning", 0)
    return enriched


async def process_dataset_file(tmp_path: str, ext: str, original_filename: str) -> Dict[str, Any]:
    """Execute the end-to-end cleaning, validation, KPI, and dashboard pipeline."""
    clean_result = await clean_dataset(tmp_path, ext)
    df: pd.DataFrame = clean_result.pop("dataframe")

    cleaned_path = tmp_path.replace(ext, "_cleaned.xlsx")
    df.to_excel(cleaned_path, index=False, engine="openpyxl")

    validation_stats = validate_dataset(df)
    validation_stats = enrich_validation_stats(validation_stats, clean_result)
    dashboard_payload = build_dashboard_payload(df)

    summary_prompt = (
        "Summarize the 3-4 most important patterns or trends in this dataset in plain English. "
        "Reference specific numbers, categories, or time periods where relevant. "
        "Keep it concise — 4-6 sentences total, written for a business audience, not a data analyst."
    )
    executive_summary = None
    try:
        if rag_service and getattr(rag_service, "chain", None):
            summary_result = await rag_service.query(summary_prompt, [])
            executive_summary = summary_result.get("response")
            if executive_summary and executive_summary.startswith("["):
                executive_summary = None
        elif not getattr(rag_service, "last_init_error", None) and not getattr(rag_service, "vectorstore", None):
            executive_summary = None
    except Exception as exc:
        logger.warning("Executive summary generation skipped: %s", exc)

    if executive_summary:
        dashboard_payload["executive_summary"] = executive_summary

    dashboard_path = generate_pbix(df, dashboard_payload)

    try:
        await rag_service.index_document(cleaned_path, original_filename, ".xlsx")
        logger.info("indexed cleaned dataset for chat filename=%s", original_filename)
    except Exception as exc:
        logger.warning("chat indexing skipped after pipeline completion: %s", exc)

    logger.info(
        "pipeline complete filename=%s rows=%s columns=%s",
        original_filename,
        len(df),
        len(df.columns),
    )

    return {
        "dataframe": df,
        "cleaned_path": cleaned_path,
        "dashboard_path": dashboard_path,
        "validation_stats": validation_stats,
        "dashboard_payload": dashboard_payload,
    }
