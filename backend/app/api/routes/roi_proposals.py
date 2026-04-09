"""
Step 22 — AI ROI 제안 API

GET  /roi-proposals/?job_id=X         → 제안 목록 (pending 우선)
PATCH /roi-proposals/{id}             → 확인/거부/폴리곤 수정
POST  /roi-proposals/{id}/confirm     → 확정 (확인된 폴리곤을 ROIConfig에 자동 등록)
"""

import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.roi_config import ROIConfig
from app.models.roi_proposal import ROIProposal

router = APIRouter(prefix="/roi-proposals", tags=["roi-proposals"])


# ── Pydantic 스키마 ───────────────────────────────────────────────────────────

class ROIProposalResponse(BaseModel):
    id: int
    job_id: int
    polygon_points: list
    status: str
    confidence_score: float
    frame_count: int
    confirmed_polygon: Optional[list]
    created_at: datetime
    reviewed_at: Optional[datetime]

    class Config:
        from_attributes = True

    @classmethod
    def from_orm_custom(cls, obj: ROIProposal):
        return cls(
            id=obj.id,
            job_id=obj.job_id,
            polygon_points=json.loads(obj.polygon_points),
            status=obj.status,
            confidence_score=obj.confidence_score,
            frame_count=obj.frame_count,
            confirmed_polygon=json.loads(obj.confirmed_polygon) if obj.confirmed_polygon else None,
            created_at=obj.created_at,
            reviewed_at=obj.reviewed_at,
        )


class ROIProposalPatch(BaseModel):
    status: Optional[str] = None           # "confirmed" | "rejected"
    polygon_points: Optional[list] = None  # 사용자 수정 폴리곤


# ── 엔드포인트 ────────────────────────────────────────────────────────────────

@router.get("/", response_model=list[ROIProposalResponse])
def list_proposals(job_id: int, db: Session = Depends(get_db)):
    """job_id 기준 제안 목록. pending 먼저, 최신순 정렬."""
    rows = (
        db.query(ROIProposal)
        .filter(ROIProposal.job_id == job_id)
        .order_by(
            ROIProposal.status == "pending",  # pending=True → 먼저
            ROIProposal.created_at.desc(),
        )
        .all()
    )
    return [ROIProposalResponse.from_orm_custom(r) for r in rows]


@router.get("/pending-count")
def pending_count(job_id: int, db: Session = Depends(get_db)):
    """미확인 제안 수 (프론트 배지용)."""
    count = (
        db.query(ROIProposal)
        .filter(ROIProposal.job_id == job_id, ROIProposal.status == "pending")
        .count()
    )
    return {"count": count}


@router.patch("/{proposal_id}", response_model=ROIProposalResponse)
def update_proposal(proposal_id: int, payload: ROIProposalPatch, db: Session = Depends(get_db)):
    """제안 상태 변경 또는 폴리곤 수정."""
    prop = db.query(ROIProposal).filter(ROIProposal.id == proposal_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Proposal not found")

    if payload.status in ("confirmed", "rejected", "pending"):
        prop.status = payload.status
        prop.reviewed_at = datetime.utcnow()

    if payload.polygon_points is not None:
        prop.confirmed_polygon = json.dumps(payload.polygon_points)

    db.commit()
    db.refresh(prop)
    return ROIProposalResponse.from_orm_custom(prop)


@router.post("/{proposal_id}/confirm")
def confirm_proposal(proposal_id: int, db: Session = Depends(get_db)):
    """
    제안 확정 → ROIConfig에 자동 등록.
    confirmed_polygon이 있으면 그것을, 없으면 원본 polygon_points를 사용.
    """
    prop = db.query(ROIProposal).filter(ROIProposal.id == proposal_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Proposal not found")

    polygon = prop.confirmed_polygon if prop.confirmed_polygon else prop.polygon_points

    # ROIConfig 생성
    roi = ROIConfig(
        job_id=prop.job_id,
        name=f"AI 자동 ROI (제안 #{prop.id})",
        polygon_points=polygon,
        rule_type="clearance",
    )
    db.add(roi)

    prop.status = "confirmed"
    prop.reviewed_at = datetime.utcnow()

    db.commit()
    db.refresh(prop)

    return {"ok": True, "roi_config_id": roi.id, "proposal_id": prop.id}
