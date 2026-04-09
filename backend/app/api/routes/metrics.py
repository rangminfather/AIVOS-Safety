from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.resource_metric import ResourceMetric
from app.services.resource_monitor_service import get_current_metrics

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/current")
def current_metrics():
    """지금 이 순간의 자원 사용률 (DB 저장 없이 바로 반환)."""
    return get_current_metrics()


@router.get("/history")
def metrics_history(
    job_id: int | None = Query(None),
    limit: int = Query(60, ge=1, le=300),  # 기본 60개 = 2분치 (2초 간격)
    db: Session = Depends(get_db),
):
    """시계열 메트릭 반환 (최신순 → 프론트에서 역순 표시)."""
    q = db.query(ResourceMetric).order_by(ResourceMetric.id.desc())
    if job_id is not None:
        q = q.filter(ResourceMetric.job_id == job_id)
    rows = q.limit(limit).all()
    # 오래된 것부터 정렬 (차트용)
    rows.reverse()
    return [
        {
            "id": r.id,
            "job_id": r.job_id,
            "cpu_percent": r.cpu_percent,
            "memory_percent": r.memory_percent,
            "gpu_percent": r.gpu_percent,
            "vram_percent": r.vram_percent,
            "temperature": r.temperature,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
