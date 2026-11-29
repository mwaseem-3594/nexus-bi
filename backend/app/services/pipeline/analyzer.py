
from pathlib import Path

import pandas as pd

from backend.app.services.ingestion.loader import load_dataset
from backend.app.services.profiling.profiler import profile_dataset
from backend.app.services.validation.validator import validate_dataset
from backend.app.services.metrics.calculator import calculate_sales_metrics
from backend.app.services.insights.analyzer import analyze_sales_insights


def analyze_dataframe(dataframe: pd.DataFrame) -> dict:
    """
    Run the complete Nexus BI analysis pipeline on a DataFrame.

    Workflow:
    1. Profile the dataset.
    2. Validate the dataset.
    3. Stop if validation fails.
    4. Calculate financial metrics.
    5. Generate business insights.
    """

    # Check that the input is a Pandas DataFrame.
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a Pandas DataFrame.")

    # STEP 1: PROFILE
    profile = profile_dataset(dataframe)

    # STEP 2: VALIDATE
    validation = validate_dataset(dataframe)

    # Stop the pipeline if validation finds errors.
    if validation["status"] != "passed":
        return {
            "status": "failed",
            "message": "Dataset validation failed. Analysis stopped.",
            "profile": profile,
            "validation": validation,
            "metrics": None,
            "insights": None,
        }

    # STEP 3: CALCULATE FINANCIAL METRICS
    metrics = calculate_sales_metrics(dataframe)

    # STEP 4: GENERATE BUSINESS INSIGHTS
    insights = analyze_sales_insights(dataframe)

    # Return the complete analysis.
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
    """

    # STEP 1: LOAD DATASET
    dataframe = load_dataset(file_path, sheet_name=sheet_name)

    # STEP 2: RUN THE ANALYSIS PIPELINE
    result = analyze_dataframe(dataframe)

    # Include the source filename in the result.
    result["file_name"] = Path(file_path).name

    return result
