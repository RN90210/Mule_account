"""
Ingest router — CSV upload and pipeline status tracking.
"""

import os
import asyncio
import tempfile

from fastapi import APIRouter, UploadFile, File, BackgroundTasks

from models.schemas import APIResponse
from services.security import hash_file, encrypt_file
from services.pipeline import create_job, run_pipeline, job_store

router = APIRouter()

# Store file hashes keyed by job_id
file_hashes: dict[str, str] = {}


@router.post("/ingest", response_model=APIResponse)
async def ingest_csv(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
):
    """Accept a CSV upload, encrypt it, and kick off the ML pipeline."""
    try:
        # Save uploaded file to a temp location
        upload_dir = os.path.join(tempfile.gettempdir(), "mule_uploads")
        os.makedirs(upload_dir, exist_ok=True)
        filepath = os.path.join(upload_dir, file.filename or "upload.csv")

        contents = await file.read()
        with open(filepath, "wb") as f:
            f.write(contents)

        # Compute SHA-256 hash for integrity verification
        sha_hash = hash_file(filepath)

        # Encrypt the file (deletes the plaintext)
        enc_path = encrypt_file(filepath)

        # Create a pipeline job
        job_id = create_job()
        file_hashes[job_id] = sha_hash

        # Run the pipeline in the background
        background_tasks.add_task(run_pipeline, job_id, enc_path)

        return APIResponse(
            success=True,
            data={"job_id": job_id, "status": "processing"},
        )
    except Exception as exc:
        return APIResponse(success=False, error=str(exc))


@router.get("/status/{job_id}", response_model=APIResponse)
async def get_status(job_id: str):
    """Return the current pipeline stage for *job_id*."""
    status = job_store.get(job_id)
    if not status:
        return APIResponse(success=False, error=f"Unknown job: {job_id}")
    return APIResponse(success=True, data=status)
