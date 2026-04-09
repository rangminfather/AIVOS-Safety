"""
Step 17 — 사용자 피드백 API

POST /feedback/          — 피드백 저장 (오탐/미탐/정탐)
GET  /feedback/          — 피드백 목록 조회 (job_id 필터)
GET  /feedback/export/{job_id} — 학습용 JSON 내보내기
GET  /feedback/summary/{job_id} — job별 집계 (fp/fn/tp 건수)
"""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.core.database import get_db
from app.models.detection_feedback import DetectionFeedback
from app.models.event import Event

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackCreate(BaseModel):
    job_id: int
    event_id: int | None = None
    feedback_type: str        # "fp" | "fn" | "tp"
    class_label: str | None = None
    notes: str | None = None


class FeedbackResponse(BaseModel):
    id: int
    job_id: int
    event_id: int | None
    feedback_type: str
    class_label: str | None
    notes: str | None
    created_at: datetime

    class Config:
        from_attributes = True


VALID_TYPES = {"fp", "fn", "tp"}


@router.post("/", response_model=FeedbackResponse)
def create_feedback(payload: FeedbackCreate, db: Session = Depends(get_db)):
    if payload.feedback_type not in VALID_TYPES:
        raise HTTPException(status_code=400, detail=f"feedback_type은 fp/fn/tp 중 하나여야 합니다")

    fb = DetectionFeedback(
        job_id=payload.job_id,
        event_id=payload.event_id,
        feedback_type=payload.feedback_type,
        class_label=payload.class_label,
        notes=payload.notes,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return fb


@router.get("/", response_model=list[FeedbackResponse])
def list_feedback(job_id: int, limit: int = 100, db: Session = Depends(get_db)):
    return (
        db.query(DetectionFeedback)
        .filter(DetectionFeedback.job_id == job_id)
        .order_by(DetectionFeedback.id.desc())
        .limit(limit)
        .all()
    )


@router.get("/summary/{job_id}")
def feedback_summary(job_id: int, db: Session = Depends(get_db)):
    rows = db.query(DetectionFeedback).filter(DetectionFeedback.job_id == job_id).all()
    summary = {"fp": 0, "fn": 0, "tp": 0, "total": len(rows)}
    for r in rows:
        if r.feedback_type in summary:
            summary[r.feedback_type] += 1
    return summary


@router.get("/export/{job_id}")
def export_feedback(job_id: int, db: Session = Depends(get_db)):
    """피드백과 연결된 이벤트 정보를 학습용 JSON으로 반환."""
    rows = db.query(DetectionFeedback).filter(DetectionFeedback.job_id == job_id).all()

    records = []
    for r in rows:
        event_msg = None
        if r.event_id:
            ev = db.query(Event).filter(Event.id == r.event_id).first()
            if ev:
                event_msg = ev.message

        records.append({
            "feedback_id": r.id,
            "job_id": r.job_id,
            "event_id": r.event_id,
            "event_message": event_msg,
            "feedback_type": r.feedback_type,
            "class_label": r.class_label,
            "notes": r.notes,
            "created_at": r.created_at.isoformat(),
        })

    return JSONResponse(
        content={"job_id": job_id, "count": len(records), "records": records},
        headers={"Content-Disposition": f"attachment; filename=feedback_job{job_id}.json"},
    )
