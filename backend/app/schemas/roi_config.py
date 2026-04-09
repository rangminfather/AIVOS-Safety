from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class RoiConfigCreate(BaseModel):
    job_id: int
    name: str
    polygon_points: list[list[float]]  # [[x,y], [x,y], ...] 정규화 좌표 (0~1)
    rule_type: str = "intrusion"       # intrusion / loitering (현재는 intrusion만)


class RoiConfigResponse(BaseModel):
    id: int
    job_id: int
    name: str
    polygon_points: str   # DB에는 JSON 문자열
    rule_type: str
    created_at: datetime

    class Config:
        from_attributes = True
