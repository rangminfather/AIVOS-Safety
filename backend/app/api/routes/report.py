"""
Step 32 — 리포트 API

GET /report/{job_id}/summary  → JSON 요약 (이벤트 카운트, clearance 통계, 스냅샷 수)
GET /report/{job_id}/csv      → 전체 이벤트 CSV 다운로드
"""

import csv
import io
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.analysis_job import AnalysisJob
from app.models.event import Event

router = APIRouter(prefix="/report", tags=["report"])


def _level_from_event(event: Event) -> str:
    if event.event_level == "critical":
        return "CONTACT"
    msg = event.message or ""
    if "임박" in msg:
        return "CRITICAL"
    if "근접" in msg:
        return "WARNING"
    return "WARNING"


@router.get("/{job_id}/summary")
def get_summary(job_id: int, db: Session = Depends(get_db)):
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    events = db.query(Event).filter(Event.job_id == job_id).all()

    by_type: dict[str, int] = {}
    by_level: dict[str, int] = {}
    clearance_counts: dict[str, int] = {"CONTACT": 0, "CRITICAL": 0, "WARNING": 0}
    snapshot_count = 0

    for e in events:
        by_type[e.event_type] = by_type.get(e.event_type, 0) + 1
        lv = e.event_level or "info"
        by_level[lv] = by_level.get(lv, 0) + 1
        if e.event_type == "clearance":
            cl = _level_from_event(e)
            clearance_counts[cl] = clearance_counts.get(cl, 0) + 1
        if e.snapshot_path:
            snapshot_count += 1

    return {
        "job_id":          job_id,
        "job_name":        job.name,
        "job_status":      job.status,
        "total_events":    len(events),
        "by_type":         by_type,
        "by_level":        by_level,
        "clearance":       clearance_counts,
        "snapshot_count":  snapshot_count,
        "generated_at":    datetime.utcnow().isoformat(),
    }


@router.get("/{job_id}/csv")
def download_csv(job_id: int, db: Session = Depends(get_db)):
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    events = (
        db.query(Event)
        .filter(Event.job_id == job_id)
        .order_by(Event.id.asc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "event_type", "event_level", "message", "snapshot_path", "created_at"])
    for e in events:
        writer.writerow([
            e.id,
            e.event_type,
            e.event_level or "",
            e.message or "",
            e.snapshot_path or "",
            e.created_at.strftime("%Y-%m-%d %H:%M:%S") if e.created_at else "",
        ])

    output.seek(0)
    filename = f"report_job{job_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8-sig",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
