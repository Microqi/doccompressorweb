from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.services.jobs import (
    LEVELS,
    create_job,
    get_job_status,
    get_output_path,
)
from app.services.sniff import sniff_supported_type


router = APIRouter()


@router.post("/compress")
async def compress(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    content = await file.read()
    detected = sniff_supported_type(file.filename, content)
    if detected is None:
        raise HTTPException(status_code=400, detail="Only .pdf and .docx are supported")

    try:
        job = await create_job(
            original_filename=file.filename,
            content=content,
            input_type=detected,
        )
    except ValueError as e:
        raise HTTPException(status_code=413, detail=str(e))
    return {"job_id": job.job_id, "filename": job.original_filename, "input_type": job.input_type}


@router.get("/jobs/{job_id}")
async def job_status(job_id: str):
    s = await get_job_status(job_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return s


@router.get("/jobs/{job_id}/download/{level}")
async def job_download(job_id: str, level: str):
    if level not in LEVELS:
        raise HTTPException(status_code=400, detail="Invalid level")

    path, filename = await get_output_path(job_id, level)
    if path is None:
        raise HTTPException(status_code=404, detail="Output not found (maybe still running or expired)")
    return FileResponse(path=str(path), filename=filename, media_type="application/octet-stream")


