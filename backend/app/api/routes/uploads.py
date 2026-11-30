import tempfile
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.app.services.ingestion.loader import (
    load_dataset,
    DataIngestionError,
    UnsupportedFileTypeError,
    EmptyDatasetError,
)

router = APIRouter()

MAX_FILE_SIZE = 25 * 1024 * 1024

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}


@router.post("/upload")
async def upload_dataset(file: UploadFile = File(...)):
    """Upload a CSV or Excel file and return dataset information."""

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename was provided.",
        )

    extension = Path(file.filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload CSV or XLSX.",
        )

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir) / f"uploaded_file{extension}"

            file_size = 0

            with open(temp_path, "wb") as output_file:
                while True:
                    chunk = await file.read(1024 * 1024)

                    if not chunk:
                        break

                    file_size += len(chunk)

                    if file_size > MAX_FILE_SIZE:
                        raise HTTPException(
                            status_code=413,
                            detail="File too large. Maximum size is 25 MB.",
                        )

                    output_file.write(chunk)

            if file_size == 0:
                raise HTTPException(
                    status_code=400,
                    detail="The uploaded file is empty.",
                )

            dataframe = load_dataset(str(temp_path))

            return {
                "status": "success",
                "message": "Dataset uploaded and loaded successfully.",
                "filename": Path(file.filename).name,
                "file_size_bytes": file_size,
                "row_count": len(dataframe),
                "column_count": len(dataframe.columns),
                "columns": [str(column) for column in dataframe.columns],
            }

    except HTTPException:
        raise

    except UnsupportedFileTypeError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except EmptyDatasetError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except DataIngestionError as error:
        raise HTTPException(status_code=400, detail=str(error))

    finally:
        await file.close()
