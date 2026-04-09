"""
Step 15 — 모델 추천 시스템

analyze_video_for_job(job_id) → VideoFeatures + list[ModelRecommendation]

분석 항목:
  - 해상도 / FPS
  - 평균 밝기 (야간/주간 판단)
  - 엣지 밀도 (장면 복잡도)
  - 소스 타입 (rtsp/upload)

추천 모델:
  object_detection  - YOLO 기본 탐지              ✅ 구현됨
  roi_intrusion     - ROI 영역 침범 감지           ✅ 구현됨
  night_mode        - 야간 CLAHE 전처리            🔜 Step 15+
  high_res_tile     - 고해상도 타일링 추론         🔜 Step 15+
  person_focus      - 사람 특화 (conf 낮춤)        🔜 Step 15+
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class VideoFeatures:
    width: int
    height: int
    fps: float
    source_type: str
    brightness: float       # 0~255 평균 밝기
    edge_density: float     # 0~1 엣지 밀도 (복잡도)
    is_night: bool          # brightness < 60
    is_high_res: bool       # width >= 1920
    is_crowded: bool        # edge_density > 0.12


@dataclass
class ModelRecommendation:
    model_id: str
    label: str
    priority: int           # 1(필수) ~ 3(선택)
    reason: str
    implemented: bool       # 현재 실제로 동작하는가


def _extract_features(frame: np.ndarray, fps: float, source_type: str) -> VideoFeatures:
    h, w = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    brightness = float(np.mean(gray))

    # Canny 엣지 → 전체 픽셀 대비 엣지 비율
    edges = cv2.Canny(gray, 50, 150)
    edge_density = float(np.count_nonzero(edges)) / (w * h)

    return VideoFeatures(
        width=w, height=h, fps=fps, source_type=source_type,
        brightness=round(brightness, 1),
        edge_density=round(edge_density, 4),
        is_night=brightness < 60,
        is_high_res=w >= 1920,
        is_crowded=edge_density > 0.12,
    )


def _build_recommendations(f: VideoFeatures) -> list[ModelRecommendation]:
    recs: list[ModelRecommendation] = []

    # 1. object_detection — 항상 기본 추천
    recs.append(ModelRecommendation(
        model_id="object_detection",
        label="YOLO 객체 탐지",
        priority=1,
        reason=f"{'고해상도' if f.is_high_res else '표준'} {f.width}×{f.height} 영상에서 "
               f"기본 탐지 수행 (train / car / person 등 {80}개 클래스)",
        implemented=True,
    ))

    # 2. roi_intrusion — RTSP(실시간) 또는 복잡한 장면
    if f.source_type == "rtsp" or f.is_crowded:
        recs.append(ModelRecommendation(
            model_id="roi_intrusion",
            label="ROI 침범 감지",
            priority=1,
            reason="실시간 스트림 또는 복잡한 장면에서 위험 구역 침범을 즉시 감지"
                   if f.source_type == "rtsp"
                   else f"엣지 밀도 {f.edge_density:.3f} — 복잡한 장면에서 특정 구역 모니터링 권장",
            implemented=True,
        ))
    else:
        recs.append(ModelRecommendation(
            model_id="roi_intrusion",
            label="ROI 침범 감지",
            priority=2,
            reason="원하는 영역(선로, 출입구 등)에 ROI를 그려 침범 이벤트 기록 가능",
            implemented=True,
        ))

    # 3. night_mode — 야간 영상
    if f.is_night:
        recs.append(ModelRecommendation(
            model_id="night_mode",
            label="야간 모드 (CLAHE 전처리)",
            priority=1,
            reason=f"평균 밝기 {f.brightness:.1f} — 저조도 영상. CLAHE 대비 향상으로 탐지율 개선",
            implemented=False,
        ))

    # 4. high_res_tile — 고해상도
    if f.is_high_res:
        recs.append(ModelRecommendation(
            model_id="high_res_tile",
            label="고해상도 타일링 추론",
            priority=2,
            reason=f"{f.width}×{f.height} 고해상도. 타일 분할 추론으로 소형 객체 탐지율 향상",
            implemented=False,
        ))

    # 5. person_focus — 사람이 주 관심사인 경우 (저fps + 감시 카메라)
    if f.fps <= 15 and f.source_type in ("rtsp", "upload"):
        recs.append(ModelRecommendation(
            model_id="person_focus",
            label="사람 특화 탐지",
            priority=3,
            reason=f"FPS {f.fps:.1f} — 저속 감시 카메라. 사람 클래스 conf 낮춰 미탐 최소화",
            implemented=False,
        ))

    # 6. rock_tree — 항상 제공 (낙석·수목·산사태 감지)
    from pathlib import Path as _Path
    _rt_ready = _Path("models/rock_tree_v1.pt").exists()
    recs.append(ModelRecommendation(
        model_id="rock_tree",
        label="낙석·수목·산사태 탐지",
        priority=2,
        reason="ROCK / TREE / LADNSLIDE 클래스 탐지. 주/야간 자동 전환(IR 감지 포함). "
               + ("모델 준비됨 — 즉시 활성화 가능" if _rt_ready else "모델 없음 — rock_tree_v1.pt 배치 필요"),
        implemented=_rt_ready,
    ))

    return sorted(recs, key=lambda r: r.priority)


def analyze_video_for_job(job_id: int) -> dict:
    """
    job_id의 영상을 분석해 VideoFeatures + ModelRecommendation 목록 반환.
    (동기 함수 — run_in_executor 또는 일반 호출)
    """
    from app.core.database import SessionLocal
    from app.models.analysis_job import AnalysisJob
    from app.models.video_source import VideoSource
    import app.models  # noqa

    db = SessionLocal()
    try:
        job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
        if not job:
            return {"error": "Job not found"}
        source = db.query(VideoSource).filter(VideoSource.id == job.video_source_id).first()
        if not source:
            return {"error": "VideoSource not found"}
    finally:
        db.close()

    url = source.rtsp_url if source.source_type == "rtsp" else source.file_path
    if not url:
        return {"error": "영상 경로 없음"}

    cap = cv2.VideoCapture(url)
    if not cap.isOpened():
        return {"error": f"영상 열기 실패: {url}"}

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        # 30% 지점 프레임 (대표 프레임)
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(total * 0.3)))
        ret, frame = cap.read()
        if not ret:
            return {"error": "프레임 읽기 실패"}
    finally:
        cap.release()

    features = _extract_features(frame, fps, source.source_type)
    recommendations = _build_recommendations(features)

    return {
        "features": {
            "resolution": f"{features.width}×{features.height}",
            "fps": features.fps,
            "source_type": features.source_type,
            "brightness": features.brightness,
            "edge_density": features.edge_density,
            "is_night": features.is_night,
            "is_high_res": features.is_high_res,
            "is_crowded": features.is_crowded,
        },
        "recommendations": [
            {
                "model_id": r.model_id,
                "label": r.label,
                "priority": r.priority,
                "reason": r.reason,
                "implemented": r.implemented,
            }
            for r in recommendations
        ],
    }
