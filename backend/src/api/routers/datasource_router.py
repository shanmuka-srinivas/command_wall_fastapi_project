from fastapi import FastAPI, UploadFile, File, HTTPException, APIRouter, Depends
import pandas as pd
from typing import List, Dict
from io import BytesIO

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser

router = APIRouter()


@router.post("/upload-excel/")
async def upload_excel(
    file: UploadFile = File(...),
    current_user: AuthUser = Depends(get_current_user)
):
    # Validate file extension
    if not (file.filename.endswith(".xlsx") or file.filename.endswith(".xls")):
        raise HTTPException(status_code=400, detail="Invalid file format. Please upload an Excel file.")

    try:
        contents = await file.read()

        xls = pd.ExcelFile(BytesIO(contents))

        result: Dict[str, Dict] = {}

        for sheet_name in xls.sheet_names:
            df = pd.read_excel(xls, sheet_name=sheet_name)

            preview = df.head(5).where(pd.notnull(df), None).to_dict(orient="records")

            result[sheet_name] = {
                "fields": df.columns.tolist(),
                "row_count": int(len(df)),
                "preview": preview
            }

        return {
            "filename": file.filename,
            "sheets": result
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")