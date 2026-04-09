from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
import json

from app.core.database import get_db
from app.models.analysis_job import AnalysisJob
from app.services.capacity_service import get_capacity

router = APIRouter(prefix="/capacity", tags=["capacity"])


@router.get("/")
def capacity_info(db: Session = Depends(get_db)):
    """현재 실행 중인 작업 기반 채널 수 / 부하 예측"""
    running = db.query(AnalysisJob).filter(AnalysisJob.status == "running").all()

    running_jobs = []
    for job in running:
        model_ids = ["object_detection"]
        if job.selected_models:
            try:
                model_ids = json.loads(job.selected_models)
            except Exception:
                pass
        running_jobs.append({"job_id": job.id, "model_ids": model_ids})

    return get_capacity(running_jobs)
