from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, Float
from sqlalchemy.orm import relationship

from app.core.database import Base


class VideoSource(Base):
    __tablename__ = "video_sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    source_type = Column(String(20), nullable=False)  # rtsp, upload
    rtsp_url = Column(Text, nullable=True)
    file_path = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # 카메라 캘리브레이션 — 1미터당 픽셀 수 (None이면 미보정, px 단위로만 표시)
    px_per_meter = Column(Float, nullable=True)

    analysis_jobs = relationship("AnalysisJob", back_populates="video_source")