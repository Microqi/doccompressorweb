from __future__ import annotations

import asyncio
import os
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Literal, Optional, Tuple

from app.services.docx import compress_docx_to_levels
from app.services.pdf import compress_pdf_to_levels


Level = Literal["extreme", "balanced", "basic"]
LEVELS: tuple[Level, ...] = ("extreme", "balanced", "basic")


MAX_UPLOAD_BYTES = int(os.environ.get("DOC_COMPRESSOR_MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))
JOB_TTL_SECONDS = int(os.environ.get("DOC_COMPRESSOR_JOB_TTL_SECONDS", str(60 * 60)))
JOBS_ROOT = Path(os.environ.get("DOC_COMPRESSOR_JOBS_ROOT", str(Path(__file__).resolve().parents[2] / "tmp" / "jobs")))


_executor = ThreadPoolExecutor(max_workers=int(os.environ.get("DOC_COMPRESSOR_WORKERS", "4")))
_lock = threading.Lock()
_jobs: Dict[str, Dict[str, Any]] = {}
_cleanup_task: Optional[asyncio.Task] = None


@dataclass(frozen=True)
class Job:
    job_id: str
    original_filename: str
    input_type: Literal["pdf", "docx"]


def _now() -> float:
    return time.time()


async def start_cleanup_task() -> None:
    global _cleanup_task
    JOBS_ROOT.mkdir(parents=True, exist_ok=True)
    if _cleanup_task is None or _cleanup_task.done():
        _cleanup_task = asyncio.create_task(_cleanup_loop())


async def stop_cleanup_task() -> None:
    global _cleanup_task
    if _cleanup_task is not None:
        _cleanup_task.cancel()
        try:
            await _cleanup_task
        except asyncio.CancelledError:
            pass
        except Exception:
            pass
        _cleanup_task = None


async def _cleanup_loop() -> None:
    while True:
        await asyncio.sleep(30)
        _cleanup_expired()


def _cleanup_expired() -> None:
    cutoff = _now() - JOB_TTL_SECONDS
    to_delete: list[Tuple[str, str]] = []
    with _lock:
        for job_id, j in list(_jobs.items()):
            if float(j.get("created_at", 0.0)) < cutoff:
                to_delete.append((job_id, str(j.get("dir", ""))))
                _jobs.pop(job_id, None)
    for _, d in to_delete:
        if d:
            shutil.rmtree(d, ignore_errors=True)


async def create_job(*, original_filename: str, content: bytes, input_type: Literal["pdf", "docx"]) -> Job:
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError(f"File too large (max {MAX_UPLOAD_BYTES} bytes)")

    _cleanup_expired()

    job_id = str(uuid.uuid4())
    job_dir = JOBS_ROOT / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    in_path = job_dir / f"input{'.pdf' if input_type == 'pdf' else '.docx'}"
    in_path.write_bytes(content)

    with _lock:
        _jobs[job_id] = {
            "job_id": job_id,
            "original_filename": original_filename,
            "input_type": input_type,
            "created_at": _now(),
            "dir": str(job_dir),
            "status": "queued",
            "progress": 0,
            "error": None,
            "outputs": {},  # level -> {path, filename, size_bytes}
        }

    loop = asyncio.get_running_loop()
    loop.run_in_executor(_executor, _run_job, job_id, in_path, original_filename, input_type)
    return Job(job_id=job_id, original_filename=original_filename, input_type=input_type)


def _set(job_id: str, **updates: Any) -> None:
    with _lock:
        j = _jobs.get(job_id)
        if not j:
            return
        j.update(updates)


def _run_job(job_id: str, in_path: Path, original_filename: str, input_type: Literal["pdf", "docx"]) -> None:
    try:
        _set(job_id, status="running", progress=5)

        if input_type == "pdf":
            outputs = compress_pdf_to_levels(in_path=in_path, out_dir=in_path.parent, original_filename=original_filename, set_progress=lambda p: _set(job_id, progress=p))
        else:
            outputs = compress_docx_to_levels(in_path=in_path, out_dir=in_path.parent, original_filename=original_filename, set_progress=lambda p: _set(job_id, progress=p))

        out_meta: Dict[str, Any] = {}
        for level, out_path in outputs.items():
            out_meta[level] = {
                "level": level,
                "size_bytes": out_path.stat().st_size,
                "download_url": f"/api/jobs/{job_id}/download/{level}",
                "filename": out_path.name,
            }

        _set(job_id, status="done", progress=100, outputs=out_meta)
    except Exception as e:
        _set(job_id, status="error", progress=100, error=str(e))


async def get_job_status(job_id: str) -> Optional[Dict[str, Any]]:
    _cleanup_expired()
    with _lock:
        j = _jobs.get(job_id)
        if not j:
            return None
        # Return only API-safe fields
        return {
            "job_id": j["job_id"],
            "filename": j["original_filename"],
            "input_type": j["input_type"],
            "status": j["status"],
            "progress": j.get("progress", 0),
            "outputs": list((j.get("outputs") or {}).values()),
            "error": j.get("error"),
        }


async def get_output_path(job_id: str, level: Level) -> Tuple[Optional[Path], Optional[str]]:
    _cleanup_expired()
    with _lock:
        j = _jobs.get(job_id)
        if not j:
            return None, None
        outputs = j.get("outputs") or {}
        meta = outputs.get(level)
        if not meta:
            return None, None
        path = (JOBS_ROOT / job_id / meta["filename"]).resolve()

    # Ensure it's inside the job dir.
    job_dir = (JOBS_ROOT / job_id).resolve()
    try:
        path.relative_to(job_dir)
    except Exception:
        return None, None
    if not path.exists():
        return None, None
    return path, meta["filename"]


