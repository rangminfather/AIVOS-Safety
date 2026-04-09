from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.event import Event
from app.schemas.event import EventResponse

router = APIRouter(prefix="/events", tags=["events"])


@router.get("/", response_model=list[EventResponse])
def list_events(
    job_id: int | None = Query(None, description="작업 ID 필터"),
    event_type: str | None = Query(None, description="detection / job_start / job_stop / clearance"),
    event_level: str | None = Query(None, description="info / warning / critical"),
    keyword: str | None = Query(None, description="메시지 키워드 검색"),
    date_from: str | None = Query(None, description="시작 날짜 (YYYY-MM-DD)"),
    date_to: str | None = Query(None, description="종료 날짜 (YYYY-MM-DD)"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(Event).order_by(Event.id.desc())
    if job_id is not None:
        q = q.filter(Event.job_id == job_id)
    if event_type is not None:
        q = q.filter(Event.event_type == event_type)
    if event_level is not None:
        q = q.filter(Event.event_level == event_level)
    if keyword:
        q = q.filter(Event.message.contains(keyword))
    if date_from:
        try:
            q = q.filter(Event.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            # include the entire end day
            q = q.filter(Event.created_at < datetime.fromisoformat(date_to + "T23:59:59"))
        except ValueError:
            pass
    total = q.count()
    items = q.offset(offset).limit(limit).all()
    return items


@router.get("/count")
def count_events(
    job_id: int | None = Query(None),
    event_type: str | None = Query(None),
    event_level: str | None = Query(None),
    keyword: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """필터 조건에 맞는 이벤트 총 개수 반환."""
    q = db.query(Event)
    if job_id is not None:
        q = q.filter(Event.job_id == job_id)
    if event_type is not None:
        q = q.filter(Event.event_type == event_type)
    if event_level is not None:
        q = q.filter(Event.event_level == event_level)
    if keyword:
        q = q.filter(Event.message.contains(keyword))
    if date_from:
        try:
            q = q.filter(Event.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            q = q.filter(Event.created_at < datetime.fromisoformat(date_to + "T23:59:59"))
        except ValueError:
            pass
    return {"total": q.count()}


@router.get("/summary")
def event_summary(
    job_id: int | None = Query(None),
    db: Session = Depends(get_db),
):
    """job_id별 이벤트 타입 카운트 요약."""
    q = db.query(Event)
    if job_id is not None:
        q = q.filter(Event.job_id == job_id)

    events = q.all()
    summary: dict[str, int] = {}
    for e in events:
        key = e.event_type if e.event_level == "info" else f"{e.event_type}:{e.event_level}"
        summary[key] = summary.get(key, 0) + 1
    return {"total": len(events), "breakdown": summary}
