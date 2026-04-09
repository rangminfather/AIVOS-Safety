from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class EventResponse(BaseModel):
    id: int
    job_id: int
    event_type: str          # detection / job_start / job_stop
    event_level: Optional[str] = None   # info / warning / critical
    message: Optional[str] = None
    snapshot_path: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
