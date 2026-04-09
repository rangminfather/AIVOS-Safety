import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.roi_config import ROIConfig
from app.schemas.roi_config import RoiConfigCreate, RoiConfigResponse

router = APIRouter(prefix="/roi", tags=["roi"])


@router.get("/{job_id}", response_model=list[RoiConfigResponse])
def list_roi(job_id: int, db: Session = Depends(get_db)):
    return db.query(ROIConfig).filter(ROIConfig.job_id == job_id).all()


@router.post("/", response_model=RoiConfigResponse)
def create_roi(payload: RoiConfigCreate, db: Session = Depends(get_db)):
    roi = ROIConfig(
        job_id=payload.job_id,
        name=payload.name,
        polygon_points=json.dumps(payload.polygon_points),
        rule_type=payload.rule_type,
    )
    db.add(roi)
    db.commit()
    db.refresh(roi)
    return roi


@router.delete("/{roi_id}")
def delete_roi(roi_id: int, db: Session = Depends(get_db)):
    roi = db.query(ROIConfig).filter(ROIConfig.id == roi_id).first()
    if not roi:
        raise HTTPException(status_code=404, detail="ROI not found")
    db.delete(roi)
    db.commit()
    return {"ok": True}
