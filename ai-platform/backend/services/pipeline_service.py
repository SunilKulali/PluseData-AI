from __future__ import annotations

import logging
from typing import Any, Dict

import pandas as pd

from services.cleaning_service import clean_dataset
from services.kpi_service import build_dashboard_payload
from services.powerbi_service import generate_pbix
from services.validation_service import validate_dataset

logger = logging.getLogger(__name__)


async def process_dataset_file(tmp_path: str, ext: str, original_filename: str) -> Dict[str, Any]:
    """Execute the end-to-end cleaning, validation, KPI, and dashboard pipeline."""
    clean_result = await clean_dataset(tmp_path, ext)
    df: pd.DataFrame = clean_result.pop("dataframe")

    cleaned_path = tmp_path.replace(ext, "_cleaned.xlsx")
    df.to_excel(cleaned_path, index=False, engine="openpyxl")

    validation_stats = validate_dataset(df)
    dashboard_payload = build_dashboard_payload(df)
    dashboard_path = generate_pbix(df, dashboard_payload)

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
