"""
GET /snapshot/{job_id}
영상 소스에서 프레임 한 장을 뽑아 JPEG로 반환한다.
ROI 편집기의 배경 이미지로 사용.

- upload 영상: 전체 길이의 30% 지점 프레임 (보통 내용이 있는 구간)
- RTSP: 현재 프레임 (스트림 연결 후 첫 프레임)
"""

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.database import get_db
from app.models.analysis_job import AnalysisJob
from app.models.video_source import VideoSource

router = APIRouter()


@router.get("/snapshot/{job_id}", responses={200: {"content": {"image/jpeg": {}}}})
def get_snapshot(job_id: int, db: Session = Depends(get_db)):
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    source = db.query(VideoSource).filter(VideoSource.id == job.video_source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="VideoSource not found")

    url = source.rtsp_url if source.source_type == "rtsp" else source.file_path
    if not url:
        raise HTTPException(status_code=400, detail="영상 경로가 없습니다")

    cap = cv2.VideoCapture(url)
    if not cap.isOpened():
        raise HTTPException(status_code=500, detail=f"영상을 열 수 없습니다: {url}")

    try:
        if source.source_type == "upload":
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            target = max(0, int(total * 0.3))
            cap.set(cv2.CAP_PROP_POS_FRAMES, target)

        ret, frame = cap.read()
        if not ret:
            raise HTTPException(status_code=500, detail="프레임 읽기 실패")

        # 전송 크기 최적화: 가로 960px로 리사이즈
        h, w = frame.shape[:2]
        if w > 960:
            scale = 960 / w
            frame = cv2.resize(frame, (960, int(h * scale)))

        _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return Response(content=buf.tobytes(), media_type="image/jpeg")
    finally:
        cap.release()
