"""
Job Runner — 실행 중인 분석 작업을 asyncio Task로 관리한다.

구조:
  _running_jobs: dict[job_id → asyncio.Task]

흐름:
  start_job_task()  →  asyncio.create_task(run_job())  →  video_ingest.ingest_loop()
  stop_job_task()   →  task.cancel()  →  ingest_loop의 CancelledError 처리
"""

import asyncio
import logging
from typing import Optional

from app.workers.video_ingest import ingest_loop

logger = logging.getLogger(__name__)

# job_id → asyncio.Task
_running_jobs: dict[int, asyncio.Task] = {}


def get_running_job_ids() -> list[int]:
    return [jid for jid, task in _running_jobs.items() if not task.done()]


def is_running(job_id: int) -> bool:
    task = _running_jobs.get(job_id)
    return task is not None and not task.done()


async def _run_job(job_id: int, source_type: str, source_url: Optional[str], selected_models: list[str] | None = None) -> None:
    logger.info(f"[JobRunner] job {job_id} 시작 (type={source_type}, models={selected_models})")
    try:
        await ingest_loop(job_id, source_type, source_url, selected_models)
    except asyncio.CancelledError:
        logger.info(f"[JobRunner] job {job_id} 취소됨")
    except Exception as e:
        logger.error(f"[JobRunner] job {job_id} 오류: {e}")
    finally:
        _running_jobs.pop(job_id, None)
        logger.info(f"[JobRunner] job {job_id} 종료")


def start_job_task(job_id: int, source_type: str, source_url: Optional[str], selected_models: list[str] | None = None) -> asyncio.Task:
    if is_running(job_id):
        logger.warning(f"[JobRunner] job {job_id} 이미 실행 중 — 중복 시작 무시")
        return _running_jobs[job_id]

    task = asyncio.create_task(_run_job(job_id, source_type, source_url, selected_models))
    _running_jobs[job_id] = task
    return task


def stop_job_task(job_id: int) -> bool:
    task = _running_jobs.get(job_id)
    if task is None or task.done():
        logger.warning(f"[JobRunner] job {job_id} 실행 중 아님 — stop 무시")
        return False
    task.cancel()
    return True
