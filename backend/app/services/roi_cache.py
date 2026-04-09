"""DB에서 job의 ROI 설정을 읽어온다. (동기 함수, run_in_executor용)"""

from app.core.database import SessionLocal
from app.models.roi_config import ROIConfig


def get_roi_configs_for_job(job_id: int) -> list[dict]:
    db = SessionLocal()
    try:
        rows = db.query(ROIConfig).filter(ROIConfig.job_id == job_id).all()
        return [
            {"id": r.id, "name": r.name, "polygon_points": r.polygon_points, "rule_type": r.rule_type}
            for r in rows
        ]
    finally:
        db.close()
