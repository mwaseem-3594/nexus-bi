
from pathlib import Path

import pandas as pd

from backend.app.services.ingestion.loader import load_dataset
from backend.app.services.profiling.profiler import profile_dataset
from backend.app.services.validation.validator import validate_dataset
from backend.app.services.metrics.calculator import calculate_sales_metrics
from backend.app.services.insights.analyzer import analyze_sales_insights


def _failed_result(
    message: str,
    profile: dict,
    validation: dict,
    metrics=None,
    insights=None,
) -> dict:
    """Create a consistent failed-analysis response."""

    return {
        "status": "failed",
        "message": message,
        "profile": profile,
        "validation": validation,
        "metrics": metrics,
        "insights": insights,
    }


def analyze_dataframe(dataframe: pd.DataFrame) -> dict:
    """
    Run the complete Nexus BI analysis pipeline on a DataFrame.

    Workflow:
    1. Check input.
    2. Profile the dataset.
    3. Validate the dataset.
    4. Stop if validation fails.
    5. Calculate financial metrics.
    6. Generate business insights.
    7. Return the complete analysis.
    """

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    # STEP 1: PROFILE
    profile = profile_dataset(dataframe)

    # STEP 2: VALIDATE
    validation = validate_dataset(dataframe)

    # STEP 3: STOP IF VALIDATION FAILS
    if validation.get("status") != "passed":
        return _failed_result(
            message="Dataset validation failed. Analysis stopped.",
            profile=profile,
            validation=validation,
        )

    # STEP 4: CALCULATE FINANCIAL METRICS
    try:
        metrics = calculate_sales_metrics(dataframe)

    except (ValueError, TypeError) as error:
        return _failed_result(
            message=f"Financial metrics calculation failed: {error}",
            profile=profile,
            validation=validation,
        )

    # STEP 5: GENERATE BUSINESS INSIGHTS
    try:
        insights = analyze_sales_insights(dataframe)

    except (ValueError, TypeError) as error:
        return _failed_result(
            message=f"Business insights generation failed: {error}",
            profile=profile,
            validation=validation,
            metrics=metrics,
        )

    # STEP 6: RETURN COMPLETE ANALYSIS
    return {
        "status": "success",
        "message": "Nexus BI analysis completed successfully.",
        "profile": profile,
        "validation": validation,
        "metrics": metrics,
        "insights": insights,
    }


def analyze_file(file_path: str | Path, sheet_name=0) -> dict:
    """
    Load a CSV or Excel file and run the complete analysis pipeline.

    Parameters:
        file_path: Path to the input file.
        sheet_name: Excel sheet name or index. Defaults to 0.

    Returns:
        Complete analysis dictionary with the source filename.
    """

    file_path = Path(file_path)

    # STEP 1: LOAD DATASET
    dataframe = load_dataset(
        file_path,
        sheet_name=sheet_name,
    )

    # STEP 2: RUN ANALYSIS
    result = analyze_dataframe(dataframe)

    # STEP 3: ADD SOURCE FILENAME
    result["file_name"] = file_path.name

    return result
