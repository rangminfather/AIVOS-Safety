from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ROIConfig(Base):
    __tablename__ = "roi_configs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("analysis_jobs.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    polygon_points: Mapped[str] = mapped_column(Text, nullable=False)  # JSON string
    rule_type: Mapped[str] = mapped_column(String(50), default="intrusion", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)