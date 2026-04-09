from datetime import datetime
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.analysis_job import AnalysisJob


def get_job_or_404(db: Session, job_id: int) -> AnalysisJob:
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
    return job


def start_job(db: Session, job_id: int) -> AnalysisJob:
    job = get_job_or_404(db, job_id)

    if job.status == "running":
        raise HTTPException(status_code=400, detail="이미 실행 중인 작업입니다.")

    job.status = "running"
    job.started_at = datetime.utcnow()
    job.stopped_at = None

    db.commit()
    db.refresh(job)
    return job


def stop_job(db: Session, job_id: int) -> AnalysisJob:
    job = get_job_or_404(db, job_id)

    if job.status != "running":
        raise HTTPException(status_code=400, detail="실행 중인 작업만 중지할 수 있습니다.")

    job.status = "stopped"
    job.stopped_at = datetime.utcnow()

    db.commit()
    db.refresh(job)
    return job