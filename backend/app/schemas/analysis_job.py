from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class AnalysisJobCreate(BaseModel):
    name: str
    video_source_id: int
    selected_models: Optional[List[str]] = None
    recommended_models: Optional[List[str]] = None


class AnalysisJobResponse(BaseModel):
    id: int
    name: str
    video_source_id: int
    status: str
    selected_models: Optional[str] = None    # DB에는 JSON 문자열로 저장
    recommended_models: Optional[str] = None
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


# 라우터에서 쓰던 이름과 호환
AnalysisJobRead = AnalysisJobResponse
