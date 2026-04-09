"""
Step 22 — AI 자동 ROI 제안 DB 모델

전차선 탐지 기반으로 AI가 자동 생성한 ROI 제안을 저장.
사용자가 확인/수정/거부할 수 있으며, 일정 시간 미응답 시 auto_confirmed.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import String, DateTime, ForeignKey, Text, Float, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ROIProposal(Base):
    __tablename__ = "roi_proposals"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("analysis_jobs.id"), nullable=False, index=True)

    # 제안 폴리곤 (정규화 좌표 JSON: [[x,y], ...])
    polygon_points: Mapped[str] = mapped_column(Text, nullable=False)

    # 상태: pending / confirmed / rejected / auto_confirmed
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)

    # AI 신뢰도 정보
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    frame_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # 연속 탐지 프레임 수

    # 사용자가 수정한 폴리곤 (수정 없이 확인하면 polygon_points와 동일)
    confirmed_polygon: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
