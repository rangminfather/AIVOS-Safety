"""
MetricsCollector — job 실행 중 자원 사용률을 2초마다 수집해 DB에 저장한다.

job_runner에서 작업 시작/중지 시 같이 시작/중지.
"""

import asyncio
import logging

from app.services.resource_monitor_service import get_current_metrics
from app.core.database import SessionLocal
from app.models.resource_metric import ResourceMetric

logger = logging.getLogger(__name__)

COLLECT_INTERVAL = 2  # 초

# job_id → asyncio.Task
_collector_tasks: dict[int, asyncio.Task] = {}


async def _collect_loop(job_id: int) -> None:
    logger.info(f"[MetricsCollector] job {job_id} 수집 시작")
    try:
        while True:
            await asyncio.sleep(COLLECT_INTERVAL)
            metrics = await asyncio.get_event_loop().run_in_executor(
                None, get_current_metrics
            )
            await asyncio.get_event_loop().run_in_executor(
                None, _save, job_id, metrics
            )
    except asyncio.CancelledError:
        logger.info(f"[MetricsCollector] job {job_id} 수집 중지")
        raise


def _save(job_id: int, metrics: dict) -> None:
    db = SessionLocal()
    try:
        row = ResourceMetric(
            job_id=job_id,
            cpu_percent=metrics["cpu_percent"],
            memory_percent=metrics["memory_percent"],
            gpu_percent=metrics["gpu_percent"],
            vram_percent=metrics["vram_percent"],
            temperature=metrics["temperature"],
        )
        db.add(row)
        db.commit()
    except Exception as e:
        logger.error(f"[MetricsCollector] DB 저장 오류: {e}")
        db.rollback()
    finally:
        db.close()


def start_collection(job_id: int) -> None:
    if job_id in _collector_tasks and not _collector_tasks[job_id].done():
        return
    task = asyncio.create_task(_collect_loop(job_id))
    _collector_tasks[job_id] = task


def stop_collection(job_id: int) -> None:
    task = _collector_tasks.get(job_id)
    if task and not task.done():
        task.cancel()
