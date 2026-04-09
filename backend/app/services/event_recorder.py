"""
이벤트 기록 서비스

- record_detections(): YOLO 탐지 결과 → events 테이블 저장
- debounce: 같은 job + 같은 class_name 은 EVENT_COOLDOWN 초에 1회만 저장
- record_job_event(): 작업 시작/중지 이벤트 저장

run_in_executor 안에서 호출되므로 동기 함수.
"""

import logging
from datetime import datetime

from app.core.database import SessionLocal
from app.models.event import Event
from app.engines.detection.yolo_detector import Detection
from app.engines.clearance.clearance_engine import ClearanceResult, ClearanceLevel

logger = logging.getLogger(__name__)

EVENT_COOLDOWN = 5  # 초 — 같은 클래스 중복 저장 방지

# (job_id, class_name) → 마지막 저장 시각
_last_recorded: dict[tuple[int, str], datetime] = {}

# Clearance 등급 → 이벤트 레벨 매핑
_CLEARANCE_EVENT_LEVEL: dict[ClearanceLevel, str] = {
    ClearanceLevel.CONTACT:  "critical",
    ClearanceLevel.CRITICAL: "warning",
    ClearanceLevel.WARNING:  "warning",
    ClearanceLevel.SAFE:     "info",
}

# 클래스별 위험 등급
_LEVEL_MAP: dict[str, str] = {
    "person":     "warning",   # 선로 근처 사람 → 경고
    "train":      "info",
    "car":        "info",
    "truck":      "info",
    "motorcycle": "warning",
    "bicycle":    "warning",
}


def _should_record(job_id: int, class_name: str) -> bool:
    key = (job_id, class_name)
    now = datetime.utcnow()
    last = _last_recorded.get(key)
    if last is None or (now - last).total_seconds() >= EVENT_COOLDOWN:
        _last_recorded[key] = now
        return True
    return False


def record_detections(job_id: int, detections: list[Detection]) -> int:
    """탐지 결과를 DB에 저장. 저장된 이벤트 수 반환. (동기 함수)"""
    to_save = [d for d in detections if _should_record(job_id, d.class_name)]
    if not to_save:
        return 0

    db = SessionLocal()
    try:
        for det in to_save:
            level = _LEVEL_MAP.get(det.class_name, "info")
            event = Event(
                job_id=job_id,
                event_type="detection",
                event_level=level,
                message=f"{det.class_name} 탐지 (신뢰도: {det.confidence:.0%})",
            )
            db.add(event)
        db.commit()
        return len(to_save)
    except Exception as e:
        logger.error(f"[EventRecorder] job {job_id} DB 저장 오류: {e}")
        db.rollback()
        return 0
    finally:
        db.close()


def record_intrusion_events(
    job_id: int,
    intrusions: list[tuple],  # (Detection, roi_name, polygon_json)
) -> int:
    """ROI 침범 이벤트 저장. debounce 키: (job_id, roi_name, class_name)"""
    to_save = [
        (det, roi_name)
        for det, roi_name, _ in intrusions
        if _should_record(job_id, f"roi:{roi_name}:{det.class_name}")
    ]
    if not to_save:
        return 0

    db = SessionLocal()
    try:
        for det, roi_name in to_save:
            event = Event(
                job_id=job_id,
                event_type="intrusion",
                event_level="warning",
                message=f"[{roi_name}] {det.class_name} 침범 (신뢰도: {det.confidence:.0%})",
            )
            db.add(event)
        db.commit()
        return len(to_save)
    except Exception as e:
        logger.error(f"[EventRecorder] ROI 침범 저장 오류: {e}")
        db.rollback()
        return 0
    finally:
        db.close()


def record_clearance_event(
    job_id: int,
    result: ClearanceResult,
    snapshot_path: str | None = None,
) -> bool:
    """
    Clearance 판정 결과를 이벤트로 저장.
    SAFE는 저장하지 않음. debounce: (job_id, clearance_level) 기준 5초.
    snapshot_path: 위험 프레임 저장 경로 (있으면 Event.snapshot_path에 기록)
    반환: 저장 여부
    """
    if result.level == ClearanceLevel.SAFE:
        return False
    if not _should_record(job_id, f"clearance:{result.level.value}"):
        return False

    dist_text = (
        f"{result.min_distance_m:.2f}m" if result.min_distance_m is not None
        else f"{result.min_distance_px:.0f}px"
    )
    level_map = {
        ClearanceLevel.CONTACT:  "접촉",
        ClearanceLevel.CRITICAL: "임박",
        ClearanceLevel.WARNING:  "근접",
    }
    label = level_map.get(result.level, result.level.value)

    db = SessionLocal()
    try:
        event = Event(
            job_id=job_id,
            event_type="clearance",
            event_level=_CLEARANCE_EVENT_LEVEL.get(result.level, "warning"),
            message=f"[식생 이격] {label} — 최소거리 {dist_text}",
            snapshot_path=snapshot_path,
        )
        db.add(event)
        db.commit()
        return True
    except Exception as e:
        logger.error(f"[EventRecorder] clearance 이벤트 저장 오류: {e}")
        db.rollback()
        return False
    finally:
        db.close()


def record_rock_tree_events(job_id: int, detections: list) -> int:
    """
    낙석·수목 탐지 결과 저장.
    detections: list[RockTreeDetection] (class_name, confidence, mode 필드 사용)
    """
    _LEVEL_MAP_RT = {
        "ROCK":      "warning",
        "TREE":      "warning",
        "LADNSLIDE": "critical",
    }
    to_save = [d for d in detections if _should_record(job_id, f"rt:{d.class_name}")]
    if not to_save:
        return 0

    db = SessionLocal()
    try:
        for det in to_save:
            level = _LEVEL_MAP_RT.get(det.class_name, "warning")
            label = {"ROCK": "낙석", "TREE": "수목", "LADNSLIDE": "산사태"}.get(det.class_name, det.class_name)
            ir_tag = " [IR모드]" if getattr(det, "mode", "day") == "night" else ""
            event = Event(
                job_id=job_id,
                event_type="detection",
                event_level=level,
                message=f"{label}({det.class_name}) 탐지 (신뢰도: {det.confidence:.0%}){ir_tag}",
            )
            db.add(event)
        db.commit()
        return len(to_save)
    except Exception as e:
        logger.error(f"[EventRecorder] 낙석·수목 이벤트 저장 오류: {e}")
        db.rollback()
        return 0
    finally:
        db.close()


def record_job_event(job_id: int, event_type: str, message: str = "") -> None:
    """작업 시작/중지 이벤트 저장. (동기 함수)"""
    db = SessionLocal()
    try:
        event = Event(
            job_id=job_id,
            event_type=event_type,
            event_level="info",
            message=message,
        )
        db.add(event)
        db.commit()
    except Exception as e:
        logger.error(f"[EventRecorder] job {job_id} 이벤트 저장 오류: {e}")
        db.rollback()
    finally:
        db.close()
