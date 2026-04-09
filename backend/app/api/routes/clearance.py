"""
Step 29 — Clearance 통계 API

GET /clearance/latest?job_id=X   → 최신 clearance 이벤트 1건
GET /clearance/stats?job_id=X    → 등급별 카운트 통계
GET /clearance/stats/all         → 전체 job 통합 요약 (Dashboard용)
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.event import Event

router = APIRouter(prefix="/clearance", tags=["clearance"])

# 메시지에서 등급 파싱
def _level_from_event(event: Event) -> str:
    if event.event_level == "critical":
        return "CONTACT"
    msg = event.message or ""
    if "임박" in msg:
        return "CRITICAL"
    if "근접" in msg:
        return "WARNING"
    return "WARNING"


@router.get("/latest")
def get_latest(job_id: int, db: Session = Depends(get_db)):
    """job의 최신 clearance 이벤트 1건. 없으면 SAFE 반환."""
    event = (
        db.query(Event)
        .filter(Event.job_id == job_id, Event.event_type == "clearance")
        .order_by(Event.id.desc())
        .first()
    )
    if not event:
        return {"job_id": job_id, "level": "SAFE", "message": None, "created_at": None}

    return {
        "job_id": job_id,
        "level": _level_from_event(event),
        "message": event.message,
        "created_at": event.created_at,
    }


@router.get("/stats")
def get_stats(job_id: int, db: Session = Depends(get_db)):
    """job의 clearance 이벤트 등급별 카운트."""
    events = (
        db.query(Event)
        .filter(Event.job_id == job_id, Event.event_type == "clearance")
        .all()
    )
    counts: dict[str, int] = {"CONTACT": 0, "CRITICAL": 0, "WARNING": 0}
    for e in events:
        lv = _level_from_event(e)
        counts[lv] = counts.get(lv, 0) + 1

    return {
        "job_id": job_id,
        "total": len(events),
        "by_level": counts,
    }


@router.get("/stats/all")
def get_stats_all(db: Session = Depends(get_db)):
    """전체 job 통합 clearance 요약 (Dashboard용)."""
    from app.models.analysis_job import AnalysisJob

    events = (
        db.query(Event)
        .filter(Event.event_type == "clearance")
        .order_by(Event.id.desc())
        .limit(500)
        .all()
    )

    counts: dict[str, int] = {"CONTACT": 0, "CRITICAL": 0, "WARNING": 0}
    for e in events:
        lv = _level_from_event(e)
        counts[lv] = counts.get(lv, 0) + 1

    # 현재 실행 중인 job별 최신 등급
    running_jobs = (
        db.query(AnalysisJob)
        .filter(AnalysisJob.status == "running")
        .all()
    )
    job_levels = []
    for job in running_jobs:
        latest = (
            db.query(Event)
            .filter(Event.job_id == job.id, Event.event_type == "clearance")
            .order_by(Event.id.desc())
            .first()
        )
        job_levels.append({
            "job_id": job.id,
            "job_name": job.name,
            "level": _level_from_event(latest) if latest else "SAFE",
        })

    return {
        "total_events": len(events),
        "by_level": counts,
        "running_jobs": job_levels,
    }
