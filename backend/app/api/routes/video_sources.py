import logging

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.video_source import VideoSource
from app.schemas.video_source import CalibrationUpdate, VideoSourceCreate, VideoSourceRead

logger = logging.getLogger(__name__)

# YOLO 클래스명을 내부 태그로 매핑
_YOLO_TAG: dict[str, list[str]] = {
    "train": ["열차", "철도"],
    "car": ["차량"],
    "truck": ["차량"],
    "bus": ["차량"],
    "person": ["인원"],
    "bicycle": ["인원"],
    "motorcycle": ["차량"],
}

_CATENARY_TAGS = ["전차선", "전철주", "철도"]
_VEG_TAGS = ["식생", "철도"]
_ROCK_TAGS = ["낙석", "수목"]

TAG_TO_MODELS: dict[str, list[str]] = {
    "전차선": ["catenary", "object_detection"],
    "전철주": ["catenary"],
    "식생": ["vegetation", "object_detection"],
    "낙석": ["rock_tree"],
    "수목": ["rock_tree"],
    "인원": ["object_detection", "person_focus"],
    "차량": ["object_detection"],
    "열차": ["object_detection"],
    "철도": ["object_detection"],
}


def _infer_scene(tags: set[str]) -> str:
    if "전차선" in tags or "전철주" in tags:
        return "철도 전차선 구간"
    if "식생" in tags and "철도" in tags:
        return "철도 식생 인접 구간"
    if "낙석" in tags or "수목" in tags:
        return "낙석·수목 위험 구간"
    if "인원" in tags:
        return "인원 접근 감시"
    if "차량" in tags:
        return "차량 감시"
    return "일반 감시"


def _recommend_models(tags: list[str]) -> list[str]:
    models: set[str] = {"object_detection"}
    for tag in tags:
        for model in TAG_TO_MODELS.get(tag, []):
            models.add(model)
    return list(models)


def _sample_and_analyze(url: str, source_type: str) -> dict:
    """샘플 프레임을 뽑아 태그와 추천 모델을 계산한다."""
    from app.engines.detection.catenary_detector import get_catenary_detector
    from app.engines.detection.rock_tree_detector import get_rock_tree_detector
    from app.engines.detection.vegetation_detector import get_vegetation_detector
    from app.engines.detection.yolo_detector import get_detector

    cap = cv2.VideoCapture(url)
    if source_type == "rtsp":
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 6000)
        cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 4000)

    if not cap.isOpened():
        return {
            "error": "영상 스트림을 열 수 없습니다.",
            "detected_tags": [],
            "scene_type": "일반 감시",
            "suggested_models": ["object_detection"],
            "sample_count": 0,
        }

    frames: list[np.ndarray] = []
    try:
        if source_type == "upload":
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            positions = [int(total * i / 6) for i in range(1, 6)] if total > 0 else [0]
            for pos in positions:
                cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
                ok, frame = cap.read()
                if ok:
                    frames.append(frame)
        else:
            for _ in range(4):
                ok, frame = cap.read()
                if ok:
                    frames.append(frame)
    except Exception as exc:
        logger.warning("[QuickAnalyze] 프레임 샘플링 오류: %s", exc)
    finally:
        cap.release()

    if not frames:
        return {
            "error": "샘플 프레임을 읽지 못했습니다.",
            "detected_tags": [],
            "scene_type": "일반 감시",
            "suggested_models": ["object_detection"],
            "sample_count": 0,
        }

    all_tags: set[str] = set()

    for frame in frames:
        try:
            dets = get_detector().infer(frame)
            for det in dets:
                for tag in _YOLO_TAG.get(det.class_name, []):
                    all_tags.add(tag)
        except Exception:
            pass

        try:
            detector = get_catenary_detector()
            if detector.is_ready and detector.infer(frame):
                all_tags.update(_CATENARY_TAGS)
        except Exception:
            pass

        try:
            detector = get_vegetation_detector()
            if detector.is_ready and detector.infer(frame):
                all_tags.update(_VEG_TAGS)
        except Exception:
            pass

        try:
            detector = get_rock_tree_detector()
            if detector.is_ready and detector.infer(frame, job_id=-1):
                all_tags.update(_ROCK_TAGS)
        except Exception:
            pass

    tags_list = sorted(all_tags)
    return {
        "detected_tags": tags_list,
        "scene_type": _infer_scene(all_tags),
        "suggested_models": _recommend_models(tags_list),
        "sample_count": len(frames),
    }


router = APIRouter(prefix="/video-sources", tags=["video-sources"])


@router.get("/", response_model=list[VideoSourceRead])
def list_video_sources(db: Session = Depends(get_db)):
    return db.query(VideoSource).order_by(VideoSource.id.desc()).all()


@router.post("/", response_model=VideoSourceRead)
def create_video_source(payload: VideoSourceCreate, db: Session = Depends(get_db)):
    if payload.source_type not in {"rtsp", "upload"}:
        raise HTTPException(status_code=400, detail="source_type must be 'rtsp' or 'upload'")

    if payload.source_type == "rtsp" and not payload.rtsp_url:
        raise HTTPException(status_code=400, detail="rtsp_url is required for rtsp source")

    if payload.source_type == "upload" and not payload.file_path:
        raise HTTPException(status_code=400, detail="file_path is required for upload source")

    source = VideoSource(
        name=payload.name,
        source_type=payload.source_type,
        rtsp_url=payload.rtsp_url,
        file_path=payload.file_path,
        description=payload.description,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@router.patch("/{source_id}/calibration", response_model=VideoSourceRead)
def set_calibration(source_id: int, payload: CalibrationUpdate, db: Session = Depends(get_db)):
    """
    카메라 캘리브레이션 설정.
    reference_m: 화면 내 기준 물체의 실제 길이(미터)
    reference_px: 기준 물체가 화면에서 차지하는 픽셀 길이
    """
    source = db.get(VideoSource, source_id)
    if not source:
        raise HTTPException(status_code=404, detail="VideoSource not found")

    source.px_per_meter = payload.reference_px / payload.reference_m
    db.commit()
    db.refresh(source)
    return source


@router.get("/{source_id}/quick-analyze")
def quick_analyze_source(source_id: int, db: Session = Depends(get_db)):
    """샘플 프레임을 분석해 장면 유형, 태그, 추천 모델을 반환한다."""
    source = db.get(VideoSource, source_id)
    if not source:
        raise HTTPException(status_code=404, detail="VideoSource not found")

    url = source.rtsp_url if source.source_type == "rtsp" else source.file_path
    if not url:
      raise HTTPException(status_code=400, detail="소스 URL이 없습니다.")

    return _sample_and_analyze(url, source.source_type)


@router.delete("/{source_id}/calibration", response_model=VideoSourceRead)
def clear_calibration(source_id: int, db: Session = Depends(get_db)):
    """캘리브레이션을 초기화한다."""
    source = db.get(VideoSource, source_id)
    if not source:
        raise HTTPException(status_code=404, detail="VideoSource not found")

    source.px_per_meter = None
    db.commit()
    db.refresh(source)
    return source
