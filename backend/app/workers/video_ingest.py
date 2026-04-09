"""
Step 9/10/11/12/13/18/21-25 — Video Ingest Loop

흐름:
  ingest_loop()
    └─ run_in_executor(cap.read)
         ├─ [Step 18] apply_clahe()           # night_mode 선택 시
         ├─ run_in_executor(_infer_roi_encode)
         │    ├─ [Step 11] YOLO 탐지
         │    ├─ [Step 13] ROI 침범 판정
         │    ├─ [Step 21] CatenaryDetector (모델 준비 시)
         │    ├─ [Step 22] 자동 ROI 제안 생성
         │    ├─ [Step 23] VegetationDetector (모델 준비 시)
         │    ├─ [Step 24] Clearance 판정 + HUD
         │    └─ [Step 25] RockTreeDetector (모델 준비 시, 주/야간 자동 전환)
         ├─ broadcaster.publish(jpeg)
         ├─ record_detections()
         ├─ record_intrusions()
         └─ record_clearance_event()

파일: 끝나면 되감기 / RTSP: 끊기면 재연결
"""

import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from app.services.frame_broadcaster import broadcaster
from app.engines.detection.yolo_detector import get_detector, Detection
from app.engines.roi.roi_engine import check_intrusions, draw_roi
from app.engines.preprocessing.clahe_processor import apply_clahe
from app.engines.preprocessing.tile_processor import tile_infer, TILE_COLS, TILE_ROWS
from app.services.event_recorder import record_detections, record_intrusion_events, record_clearance_event, record_rock_tree_events
from app.services.roi_cache import get_roi_configs_for_job
from app.engines.detection.catenary_detector import get_catenary_detector
from app.engines.detection.vegetation_detector import get_vegetation_detector
from app.engines.detection.rock_tree_detector import get_rock_tree_detector
from app.engines.roi.catenary_roi_generator import (
    generate_roi_proposal, compute_confidence, is_stable, draw_proposal,
    STABLE_FRAME_COUNT,
)
from app.engines.clearance.clearance_engine import compute_clearance, draw_clearance_hud, ClearanceLevel

logger = logging.getLogger(__name__)

STREAM_FPS   = 10
JPEG_QUALITY = 75
YOLO_ENABLED = True

# job별 전차선 연속 탐지 카운터 {job_id: int}
_catenary_frame_counters: dict[int, int] = {}
# job별 마지막으로 저장된 ROI 제안 ID {job_id: int}
_last_proposal_ids: dict[int, int] = {}
# job별 마지막 스냅샷 저장 시각 (30초 debounce)
_last_snapshot_time: dict[int, datetime] = {}

SNAPSHOT_COOLDOWN_SEC = 30
SNAPSHOT_LEVELS = {"CONTACT", "CRITICAL"}  # 이 등급만 스냅샷 저장

# ── 일시정지 / 탐색 상태 ─────────────────────────────────────────────────────
_paused_jobs: set[int] = set()
_seek_requests: dict[int, int] = {}          # job_id → target_frame
_job_media_info: dict[int, dict] = {}        # job_id → {source_type, fps, total_frames, current_frame}


def pause_job(job_id: int) -> None:
    _paused_jobs.add(job_id)

def resume_job(job_id: int) -> None:
    _paused_jobs.discard(job_id)

def request_seek(job_id: int, frame: int) -> None:
    _seek_requests[job_id] = frame

def get_media_info(job_id: int) -> dict | None:
    info = _job_media_info.get(job_id)
    if info is None:
        return None
    return {**info, "paused": job_id in _paused_jobs}

def is_paused(job_id: int) -> bool:
    return job_id in _paused_jobs


def _save_snapshot(job_id: int, frame: np.ndarray, level: str) -> str | None:
    """위험 프레임을 uploads/snapshots/{job_id}/ 에 저장. 경로 반환."""
    now = datetime.utcnow()
    last = _last_snapshot_time.get(job_id)
    if last and (now - last).total_seconds() < SNAPSHOT_COOLDOWN_SEC:
        return None  # debounce

    try:
        save_dir = Path("uploads/snapshots") / str(job_id)
        save_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{level}_{now.strftime('%Y%m%d_%H%M%S')}.jpg"
        fpath = save_dir / fname
        cv2.imwrite(str(fpath), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        _last_snapshot_time[job_id] = now
        return str(fpath)
    except Exception as e:
        logger.warning(f"[VideoIngest] 스냅샷 저장 실패: {e}")
        return None


def _save_roi_proposal(job_id: int, polygon: list, confidence: float, frame_count: int) -> int | None:
    """ROI 제안을 DB에 저장. 저장된 proposal id 반환. (동기 함수)"""
    import json
    from app.core.database import SessionLocal
    from app.models.roi_proposal import ROIProposal

    db = SessionLocal()
    try:
        prop = ROIProposal(
            job_id=job_id,
            polygon_points=json.dumps(polygon),
            status="pending",
            confidence_score=confidence,
            frame_count=frame_count,
        )
        db.add(prop)
        db.commit()
        db.refresh(prop)
        logger.info(f"[VideoIngest] job {job_id} — ROI 제안 생성 (id={prop.id}, conf={confidence:.2f})")
        return prop.id
    except Exception as e:
        logger.error(f"[VideoIngest] ROI 제안 저장 오류: {e}")
        db.rollback()
        return None
    finally:
        db.close()


def _get_active_roi_polygon(job_id: int) -> list | None:
    """확정된 ROI 제안의 폴리곤 반환 (최신 1건). (동기 함수)"""
    import json
    from app.core.database import SessionLocal
    from app.models.roi_proposal import ROIProposal

    db = SessionLocal()
    try:
        prop = (
            db.query(ROIProposal)
            .filter(
                ROIProposal.job_id == job_id,
                ROIProposal.status.in_(["confirmed", "auto_confirmed"]),
            )
            .order_by(ROIProposal.id.desc())
            .first()
        )
        if not prop:
            return None
        polygon = prop.confirmed_polygon if prop.confirmed_polygon else prop.polygon_points
        return json.loads(polygon)
    except Exception as e:
        logger.error(f"[VideoIngest] active ROI 조회 오류: {e}")
        return None
    finally:
        db.close()


def _open_capture(source_url: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(source_url)
    if source_url.startswith("rtsp://"):
        # RTSP 전용 최적화
        # 연결 타임아웃 10초 (미설정 시 무한 블로킹 가능)
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 10_000)
        # 내부 버퍼 1프레임 — 지연 최소화 (기본값 보통 10+)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        # 읽기 타임아웃 5초 — 스트림 중단 시 빠른 감지
        cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5_000)
    if not cap.isOpened():
        raise RuntimeError(f"영상 소스를 열 수 없습니다: {source_url}")
    return cap


def _infer_roi_encode(
    frame: np.ndarray,
    job_id: int,
    quality: int,
    roi_configs: list,
    active_models: list[str] | None = None,
    active_roi_polygon: list | None = None,
    px_per_meter: Optional[float] = None,
) -> tuple[bytes, list[Detection], list[tuple[Detection, str, str]], object | None, bool, str | None, list]:
    """
    스레드풀에서 실행.
    반환: (jpeg_bytes, detections, intrusions, clearance_result, should_create_proposal, snapshot_path, rock_tree_detections)
    px_per_meter: 카메라 캘리브레이션값 (1m당 픽셀). VideoSource.px_per_meter에서 전달.
    """
    if active_models is None:
        active_models = []

    detections: list[Detection] = []
    intrusions: list[tuple[Detection, str, str]] = []
    clearance_result = None
    should_create_proposal = False
    snapshot_path: str | None = None
    rock_tree_detections: list = []
    h, w = frame.shape[:2]

    # Step 18: 야간 모드 — CLAHE 전처리
    if "night_mode" in active_models:
        frame = apply_clahe(frame)
        cv2.putText(
            frame, "NIGHT MODE", (w - 160, 24),
            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2, cv2.LINE_AA
        )

    if YOLO_ENABLED:
        try:
            detector = get_detector()
            person_conf = 0.15 if "person_focus" in active_models else None
            use_tile = "high_res_tile" in active_models and w >= 1920
            if use_tile:
                detections = tile_infer(frame, detector, person_conf=person_conf)
                cv2.putText(
                    frame, f"TILE {TILE_COLS}x{TILE_ROWS}", (w - 145, 72),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 0), 2, cv2.LINE_AA
                )
            else:
                detections = detector.infer(frame, person_conf=person_conf)

            if person_conf is not None:
                cv2.putText(
                    frame, "PERSON FOCUS", (w - 195, 48),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (144, 238, 144), 2, cv2.LINE_AA
                )

            for roi in roi_configs:
                hits = check_intrusions(detections, roi["polygon_points"], w, h)
                for det in hits:
                    intrusions.append((det, roi["name"], roi["polygon_points"]))
                draw_roi(frame, roi["polygon_points"], label=roi["name"])

            frame = detector.draw(frame, detections)
        except Exception as e:
            logger.warning(f"[VideoIngest] job {job_id} YOLO 오류: {e}")

    # ── Step 21: Stage 1 — 전차선 탐지 ────────────────────────────────────────
    wire_mask = None
    catenary_det = get_catenary_detector()
    if catenary_det.is_ready and "catenary" in active_models:
        try:
            cat_detections = catenary_det.infer(frame)
            if cat_detections:
                wire_mask = catenary_det.get_wire_mask(frame, cat_detections)
                frame = catenary_det.draw(frame, cat_detections)

                # Step 22: 연속 탐지 카운터 업데이트
                _catenary_frame_counters[job_id] = _catenary_frame_counters.get(job_id, 0) + 1
                cnt = _catenary_frame_counters[job_id]

                # 안정 판정 + 미확정 ROI 없는 경우 → 제안 생성 트리거
                if is_stable(cnt) and cnt % STABLE_FRAME_COUNT == 0:
                    proposal_polygon = generate_roi_proposal(cat_detections, wire_mask, w, h)
                    if proposal_polygon:
                        should_create_proposal = True
                        # proposal_polygon을 클로저에 저장 (루프에서 처리)
                        _infer_roi_encode._pending_proposal = {
                            "polygon": proposal_polygon,
                            "confidence": compute_confidence(cat_detections),
                            "frame_count": cnt,
                        }
            else:
                _catenary_frame_counters[job_id] = 0
        except Exception as e:
            logger.warning(f"[VideoIngest] job {job_id} 전차선 탐지 오류: {e}")

    # ── Step 22: 활성 ROI 제안 오버레이 ──────────────────────────────────────
    if active_roi_polygon:
        frame = draw_proposal(frame, active_roi_polygon, confirmed=True)

    # ── Step 23: Stage 2 — 식생 탐지 (활성 ROI 내) ────────────────────────────
    veg_mask = None
    veg_det = get_vegetation_detector()
    if veg_det.is_ready and "vegetation" in active_models and active_roi_polygon:
        try:
            veg_detections = veg_det.infer(frame, roi_polygon=active_roi_polygon)
            if veg_detections:
                veg_mask = veg_det.get_vegetation_mask(frame, veg_detections)
                frame = veg_det.draw(frame, veg_detections)
        except Exception as e:
            logger.warning(f"[VideoIngest] job {job_id} 식생 탐지 오류: {e}")

    # ── Step 25: 낙석·수목 탐지 ──────────────────────────────────────────────
    rt_det = get_rock_tree_detector()
    if rt_det.is_ready and "rock_tree" in active_models:
        try:
            rock_tree_detections = rt_det.infer(frame, job_id=job_id)
            if rock_tree_detections:
                frame = rt_det.draw(frame, rock_tree_detections)
        except Exception as e:
            logger.warning(f"[VideoIngest] job {job_id} 낙석·수목 탐지 오류: {e}")

    # ── Step 24: Clearance 판정 ────────────────────────────────────────────────
    if wire_mask is not None and veg_mask is not None:
        try:
            clearance_result = compute_clearance(wire_mask, veg_mask, px_per_meter=px_per_meter)
            frame = draw_clearance_hud(frame, clearance_result)

            # Step 31: CONTACT/CRITICAL 시 스냅샷 저장
            if clearance_result.level.value in SNAPSHOT_LEVELS:
                snapshot_path = _save_snapshot(job_id, frame, clearance_result.level.value)
        except Exception as e:
            logger.warning(f"[VideoIngest] job {job_id} Clearance 판정 오류: {e}")

    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return buf.tobytes(), detections, intrusions, clearance_result, should_create_proposal, snapshot_path, rock_tree_detections

_infer_roi_encode._pending_proposal = None


def _get_px_per_meter(job_id: int) -> Optional[float]:
    """job에 연결된 VideoSource의 px_per_meter 반환. (동기 함수)"""
    from app.core.database import SessionLocal
    from app.models.analysis_job import AnalysisJob
    db = SessionLocal()
    try:
        job = db.get(AnalysisJob, job_id)
        if job and job.video_source:
            return job.video_source.px_per_meter
        return None
    except Exception:
        return None
    finally:
        db.close()


async def ingest_loop(job_id: int, source_type: str, source_url: Optional[str], selected_models: list[str] | None = None) -> None:
    if not source_url:
        logger.error(f"[VideoIngest] job {job_id} — source_url 없음")
        return

    active_models = selected_models or []
    logger.info(f"[VideoIngest] job {job_id} 시작 — type={source_type}, models={active_models}")
    loop = asyncio.get_event_loop()

    try:
        cap = await loop.run_in_executor(None, _open_capture, source_url)
    except RuntimeError as e:
        logger.error(f"[VideoIngest] job {job_id} — {e}")
        return

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        fps = 25.0
    frame_interval  = 1.0 / fps
    stream_every_n  = max(1, round(fps / STREAM_FPS))

    width  = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total  = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    logger.info(f"[VideoIngest] job {job_id} — {width}x{height} @ {fps:.1f}fps, {total}프레임")

    # 미디어 정보 등록
    _job_media_info[job_id] = {
        "source_type": source_type,
        "fps": round(fps, 2),
        "total_frames": total,
        "current_frame": 0,
    }

    frame_count = 0
    roi_reload_every = int(fps * 30)
    active_roi_reload_every = int(fps * 10)
    calibration_reload_every = int(fps * 60)  # 60초마다 캘리브레이션 재로드
    active_roi_polygon: list | None = None
    roi_configs: list = []
    px_per_meter: Optional[float] = await loop.run_in_executor(None, _get_px_per_meter, job_id)

    try:
        while True:
            # ── 일시정지 대기 ──────────────────────────────────────────────
            while job_id in _paused_jobs:
                # 일시정지 중에도 탐색 요청 처리
                if job_id in _seek_requests:
                    tgt = _seek_requests.pop(job_id)
                    await loop.run_in_executor(None, cap.set, cv2.CAP_PROP_POS_FRAMES, tgt)
                    if job_id in _job_media_info:
                        _job_media_info[job_id]["current_frame"] = tgt
                await asyncio.sleep(0.05)

            # ── 탐색 요청 처리 ─────────────────────────────────────────────
            if job_id in _seek_requests:
                tgt = _seek_requests.pop(job_id)
                await loop.run_in_executor(None, cap.set, cv2.CAP_PROP_POS_FRAMES, tgt)
                if job_id in _job_media_info:
                    _job_media_info[job_id]["current_frame"] = tgt

            ret, frame = await loop.run_in_executor(None, cap.read)

            # 현재 프레임 위치 갱신
            if job_id in _job_media_info:
                _job_media_info[job_id]["current_frame"] = int(cap.get(cv2.CAP_PROP_POS_FRAMES))

            if not ret:
                if source_type == "upload":
                    await loop.run_in_executor(
                        None, cap.set, cv2.CAP_PROP_POS_FRAMES, 0
                    )
                    if job_id in _job_media_info:
                        _job_media_info[job_id]["current_frame"] = 0
                    continue
                else:
                    logger.warning(f"[VideoIngest] job {job_id} — RTSP 끊김, 재연결")
                    cap.release()
                    await asyncio.sleep(2)
                    try:
                        cap = await loop.run_in_executor(None, _open_capture, source_url)
                    except RuntimeError:
                        await asyncio.sleep(5)
                    continue

            frame_count += 1

            # ROI 설정 주기적 갱신
            if frame_count % roi_reload_every == 1:
                roi_configs = await loop.run_in_executor(
                    None, get_roi_configs_for_job, job_id
                )

            # 활성 ROI 제안(확정) 주기적 갱신
            if frame_count % active_roi_reload_every == 1:
                active_roi_polygon = await loop.run_in_executor(
                    None, _get_active_roi_polygon, job_id
                )

            # 캘리브레이션 주기적 갱신 (사용자가 UI에서 바꾸면 반영)
            if frame_count % calibration_reload_every == 1:
                px_per_meter = await loop.run_in_executor(
                    None, _get_px_per_meter, job_id
                )

            if frame_count % stream_every_n == 0:
                jpeg_bytes, detections, intrusions, clearance_result, should_create_proposal, snapshot_path, rock_tree_detections = (
                    await loop.run_in_executor(
                        None, _infer_roi_encode,
                        frame, job_id, JPEG_QUALITY, roi_configs, active_models, active_roi_polygon, px_per_meter,
                    )
                )

                # WebSocket 전송
                if broadcaster.subscriber_count(job_id) > 0:
                    broadcaster.publish(job_id, jpeg_bytes)

                # 탐지 이벤트 저장
                if detections:
                    await loop.run_in_executor(
                        None, record_detections, job_id, detections
                    )

                # ROI 침범 이벤트 저장
                if intrusions:
                    await loop.run_in_executor(
                        None, record_intrusion_events, job_id, intrusions
                    )

                # Step 22: ROI 제안 DB 저장
                if should_create_proposal and _infer_roi_encode._pending_proposal:
                    pending = _infer_roi_encode._pending_proposal
                    _infer_roi_encode._pending_proposal = None
                    await loop.run_in_executor(
                        None, _save_roi_proposal,
                        job_id, pending["polygon"], pending["confidence"], pending["frame_count"],
                    )

                # Step 24+31: Clearance 이벤트 저장 (스냅샷 경로 포함)
                if clearance_result and clearance_result.level != ClearanceLevel.SAFE:
                    await loop.run_in_executor(
                        None, record_clearance_event, job_id, clearance_result, snapshot_path
                    )

                # Step 25: 낙석·수목 이벤트 저장
                if rock_tree_detections:
                    await loop.run_in_executor(
                        None, record_rock_tree_events, job_id, rock_tree_detections
                    )

            if frame_count % 300 == 0:
                logger.debug(f"[VideoIngest] job {job_id} — {frame_count}프레임")

            await asyncio.sleep(frame_interval)

    except asyncio.CancelledError:
        logger.info(f"[VideoIngest] job {job_id} — 취소 (총 {frame_count}프레임)")
        raise
    finally:
        cap.release()
        get_rock_tree_detector().cleanup_job(job_id)
        # 일시정지/탐색 상태 정리
        _paused_jobs.discard(job_id)
        _seek_requests.pop(job_id, None)
        _job_media_info.pop(job_id, None)
        logger.info(f"[VideoIngest] job {job_id} — VideoCapture 해제")
