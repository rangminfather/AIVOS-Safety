from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime

from app.core.database import Base


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    video_source_id = Column(Integer, ForeignKey("video_sources.id"), nullable=False)

    status = Column(String, nullable=False, default="idle")  # idle / running / stopped
    selected_models = Column(Text, nullable=True)    # JSON 문자열 e.g. '["object_detection"]'
    recommended_models = Column(Text, nullable=True) # JSON 문자열 (자동 추천 결과)

    started_at = Column(DateTime, nullable=True)
    stopped_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    video_source = relationship("VideoSource", back_populates="analysis_jobs")