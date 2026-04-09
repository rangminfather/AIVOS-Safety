from datetime import datetime
from pydantic import BaseModel, Field


class VideoSourceCreate(BaseModel):
    name: str = Field(..., max_length=100)
    source_type: str = Field(..., description="rtsp or upload")
    rtsp_url: str | None = None
    file_path: str | None = None
    description: str | None = None


class VideoSourceRead(BaseModel):
    id: int
    name: str
    source_type: str
    rtsp_url: str | None
    file_path: str | None
    description: str | None
    is_active: bool
    created_at: datetime
    px_per_meter: float | None

    class Config:
        from_attributes = True


class CalibrationUpdate(BaseModel):
    reference_m: float = Field(..., gt=0, description="기준 실거리 (미터)")
    reference_px: float = Field(..., gt=0, description="기준 실거리에 해당하는 픽셀 수")