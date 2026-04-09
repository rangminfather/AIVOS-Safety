from fastapi import APIRouter
from app.services.recommendation_service import analyze_video_for_job

router = APIRouter(prefix="/recommend", tags=["recommend"])


@router.get("/{job_id}")
def get_recommendation(job_id: int):
    """영상 특성 분석 + 모델 추천 목록 반환"""
    return analyze_video_for_job(job_id)
