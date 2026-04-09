"""
Step 31 — 스냅샷 API

GET  /snapshots/?job_id=X          → 스냅샷 목록 (clearance 이벤트 중 snapshot_path 있는 것)
GET  /snapshots/{event_id}/image   → 스냅샷 이미지 파일
"""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.event import Event

router = APIRouter(prefix="/snapshots", tags=["snapshots"])


@router.get("/")
def list_snapshots(job_id: int, limit: int = 20, db: Session = Depends(get_db)):
    rows = (
        db.query(Event)
        .filter(
            Event.job_id == job_id,
            Event.event_type == "clearance",
            Event.snapshot_path.isnot(None),
        )
        .order_by(Event.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "event_id":      r.id,
            "job_id":        r.job_id,
            "event_level":   r.event_level,
            "message":       r.message,
            "snapshot_path": r.snapshot_path,
            "created_at":    r.created_at,
        }
        for r in rows
    ]


@router.get("/{event_id}/image")
def get_snapshot_image(event_id: int, db: Session = Depends(get_db)):
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event or not event.snapshot_path:
        raise HTTPException(status_code=404, detail="스냅샷 없음")

    path = Path(event.snapshot_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="파일 없음")

    return FileResponse(str(path), media_type="image/jpeg")
