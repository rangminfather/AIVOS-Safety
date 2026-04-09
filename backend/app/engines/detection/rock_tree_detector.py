"""
Step 25 — 낙석·수목 탐지 엔진 (backup 시스템 포팅)

원본: C:/backup_c/backup/ (ROCK/TREE/LANDSLIDE 감지 시스템)
포팅 내용:
  - YOLOv8 기반 탐지 (day: rock_tree_v1.pt / night-IR: rock_tree_v1_ir.pt)
  - 주/야간 자동 전환 (luma + IR채도 판정, 30프레임 히스테리시스)
  - NMS 95% overlap 기준 중복 제거 (Shapely polygon)
  - 최소 픽셀 크기 필터 (ROCK 80×80, TREE 60×60, LADNSLIDE 120×60)

클래스명: ROCK / TREE / LADNSLIDE  ← 'LANDSLIDE'가 아닌 오타 그대로 유지
          (학습 데이터셋에 이 오타로 레이블링됨)

모델 파일: backend/models/rock_tree_v1.pt (주간)
           backend/models/rock_tree_v1_ir.pt (야간/IR, 없으면 주간 모델 fallback)
"""

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# ── 클래스 정의 ───────────────────────────────────────────────────────────────
# LADNSLIDE: 원본 데이터셋의 오타 그대로 유지 (변경 시 모델 클래스 불일치 발생)
ROCK_TREE_CLASSES = ["ROCK", "TREE", "LADNSLIDE"]

# 클래스별 BGR 색상
_CLASS_COLORS = {
    "ROCK":      (60, 120, 200),   # 갈색 계열
    "TREE":      (30, 160, 50),    # 초록
    "LADNSLIDE": (20, 60, 220),    # 빨강 계열 (위험)
}
_DEFAULT_COLOR = (100, 100, 200)

# ── 최소 픽셀 필터 (w×h px) ───────────────────────────────────────────────────
# 너무 작은 탐지는 노이즈일 가능성이 높아 필터링
_MIN_PIXEL = {
    "ROCK":      (80, 80),
    "TREE":      (60, 60),
    "LADNSLIDE": (120, 60),
}

# ── 주/야간 전환 파라미터 ─────────────────────────────────────────────────────
_MODE_STABLE_FRAMES = 30   # 연속 N프레임 동안 다른 모드여야 전환
_LUMA_NIGHT_TH     = 60    # 밝기 이하 → 야간 후보
_LUMA_DAY_TH       = 70    # 밝기 이상 → 주간 후보
_IR_AVG_DIFF_TH    = 10.0  # RGB 채널 평균 차이 < 이 값 → IR 후보
_IR_SAT_TH         = 20.0  # HSV 채도 < 이 값 → IR 확정


@dataclass
class RockTreeDetection:
    class_name: str      # "ROCK" | "TREE" | "LADNSLIDE"
    confidence: float
    x1: int
    y1: int
    x2: int
    y2: int
    mode: str = "day"    # "day" | "night"


# ── 프레임 분석 유틸 ──────────────────────────────────────────────────────────

def _get_luma(frame: np.ndarray) -> float:
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return float(np.mean(gray))


def _is_ir_frame(frame: np.ndarray) -> bool:
    """RGB 채널 차이 + HSV 채도로 IR(흑백) 프레임 판정."""
    b, g, r = cv2.split(frame)
    avg_diff = (
        np.mean(np.abs(r.astype(float) - g.astype(float))) +
        np.mean(np.abs(g.astype(float) - b.astype(float))) +
        np.mean(np.abs(r.astype(float) - b.astype(float)))
    ) / 3.0
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    sat = float(np.mean(hsv[..., 1]))
    return avg_diff < _IR_AVG_DIFF_TH and sat < _IR_SAT_TH


def _suggest_mode(frame: np.ndarray, current_mode: Optional[str]) -> tuple[str, float, bool]:
    """(제안 모드, luma, is_ir) 반환."""
    luma = _get_luma(frame)
    is_ir = _is_ir_frame(frame)

    if is_ir:
        return "night", luma, True
    if current_mode is None:
        return ("day" if luma > _LUMA_DAY_TH else "night"), luma, False
    if current_mode == "night":
        return ("day" if luma > _LUMA_DAY_TH else "night"), luma, False
    # current_mode == "day"
    return ("night" if luma < _LUMA_NIGHT_TH else "day"), luma, False


# ── NMS (백업 detection_check.py의 obj_nms_chk 포팅) ─────────────────────────

def _nms(detections: list[RockTreeDetection]) -> list[RockTreeDetection]:
    """동일 클래스 박스 95% 이상 overlap 시 합쳐서 중복 제거."""
    try:
        from shapely.geometry import Polygon as _Poly
    except ImportError:
        return detections

    dets = list(detections)
    i = len(dets)
    while i > 0:
        i -= 1
        j = len(dets)
        while j > 0:
            j -= 1
            if i == j or i >= len(dets) or j >= len(dets):
                continue
            if dets[i].class_name != dets[j].class_name:
                continue
            a, b = dets[i], dets[j]
            poly_a = _Poly([(a.x1, a.y1), (a.x2, a.y1), (a.x2, a.y2), (a.x1, a.y2)])
            poly_b = _Poly([(b.x1, b.y1), (b.x2, b.y1), (b.x2, b.y2), (b.x1, b.y2)])
            if not poly_a.intersects(poly_b):
                continue
            if poly_a.area == 0:
                continue
            overlap = (poly_a.intersection(poly_b).area / poly_a.area) * 100
            if overlap >= 95:
                # 두 박스를 union bbox로 병합, 높은 conf 유지
                merged = RockTreeDetection(
                    class_name=a.class_name,
                    confidence=max(a.confidence, b.confidence),
                    x1=min(a.x1, b.x1),
                    y1=min(a.y1, b.y1),
                    x2=max(a.x2, b.x2),
                    y2=max(a.y2, b.y2),
                    mode=a.mode,
                )
                dets[j] = merged
                dets.pop(i)
                break
    return dets


# ── 최소 픽셀 필터 ────────────────────────────────────────────────────────────

def _passes_min_pixel(det: RockTreeDetection) -> bool:
    min_w, min_h = _MIN_PIXEL.get(det.class_name, (0, 0))
    return (det.x2 - det.x1) >= min_w and (det.y2 - det.y1) >= min_h


# ── 메인 탐지기 클래스 ────────────────────────────────────────────────────────

class RockTreeDetector:
    """
    낙석·수목 탐지기.

    주/야간 자동 전환: infer(frame, job_id) 에서 job_id 별로 독립 상태 관리.
    모델은 job별로 로드되어 _job_models[job_id] 에 캐시됨.
    """

    def __init__(self, conf_threshold: float = 0.30):
        self._day_path  = Path("models") / "rock_tree_v1.pt"
        self._ir_path   = Path("models") / "rock_tree_v1_ir.pt"
        self._has_day   = self._day_path.exists()
        self._has_ir    = self._ir_path.exists()
        self.conf       = conf_threshold

        # job_id → {mode, change_cnt, model, model_path, is_switching}
        self._job_states: dict[int, dict] = {}

        if not self._has_day:
            logger.warning(
                "[RockTreeDetector] 모델 없음 (%s) — "
                "models/rock_tree_v1.pt 배치 시 자동 활성화",
                self._day_path,
            )
        else:
            logger.info(
                "[RockTreeDetector] 초기화 완료 — day=%s, ir=%s",
                self._day_path,
                self._ir_path if self._has_ir else "없음(day fallback)",
            )

    @property
    def is_ready(self) -> bool:
        return self._has_day

    # ── 내부: job 상태 초기화 ─────────────────────────────────────────────────

    def _get_state(self, job_id: int) -> dict:
        if job_id not in self._job_states:
            self._job_states[job_id] = {
                "mode": None,
                "change_cnt": 0,
                "model": None,
                "model_path": None,
                "is_switching": False,
            }
        return self._job_states[job_id]

    # ── 내부: 모델 로드 ───────────────────────────────────────────────────────

    def _load_model(self, job_id: int, mode: str):
        """job_id에 맞는 모드의 YOLO 모델 로드."""
        from ultralytics import YOLO
        st = self._get_state(job_id)

        if mode == "night" and self._has_ir:
            path = self._ir_path
        else:
            path = self._day_path  # IR 없으면 day 모델 fallback

        if st["model_path"] == str(path) and st["model"] is not None:
            return  # 이미 같은 모델 로드됨

        # 기존 모델 해제
        if st["model"] is not None:
            try:
                import torch
                st["model"].to("cpu")
                del st["model"]
                st["model"] = None
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception as e:
                logger.debug("[RockTreeDetector] 모델 해제 오류 (무시): %s", e)

        try:
            logger.info("[RockTreeDetector] job %d 모델 로드: %s (%s)", job_id, path, mode)
            st["model"] = YOLO(str(path))
            st["model_path"] = str(path)
            logger.info("[RockTreeDetector] job %d 로드 완료", job_id)
        except Exception as e:
            logger.error("[RockTreeDetector] job %d 모델 로드 실패: %s", job_id, e)
            st["model"] = None
            st["model_path"] = None

    # ── 내부: 주/야간 전환 로직 ──────────────────────────────────────────────

    def _update_mode(self, job_id: int, frame: np.ndarray) -> str:
        st = self._get_state(job_id)
        suggested, luma, is_ir = _suggest_mode(frame, st["mode"])

        if st["mode"] is None:
            st["mode"] = suggested
            logger.info(
                "[RockTreeDetector] job %d 초기 모드: %s (luma=%.1f, IR=%s)",
                job_id, suggested, luma, is_ir,
            )
            return suggested

        if suggested != st["mode"]:
            st["change_cnt"] += 1
            if st["change_cnt"] >= _MODE_STABLE_FRAMES:
                old = st["mode"]
                st["mode"] = suggested
                st["change_cnt"] = 0
                logger.info(
                    "[RockTreeDetector] job %d 모드 전환: %s → %s (luma=%.1f)",
                    job_id, old, suggested, luma,
                )
        else:
            st["change_cnt"] = 0

        return st["mode"]

    # ── public API ────────────────────────────────────────────────────────────

    def infer(
        self,
        frame: np.ndarray,
        job_id: int = 0,
    ) -> list[RockTreeDetection]:
        """
        낙석·수목 탐지 추론.

        job_id: 주/야간 상태 관리에 사용 (채널 식별자).
        """
        if not self._has_day:
            return []

        mode = self._update_mode(job_id, frame)
        self._load_model(job_id, mode)

        st = self._get_state(job_id)
        if st["model"] is None:
            return []

        try:
            results = st["model"](frame, conf=self.conf, verbose=False)
        except Exception as e:
            logger.warning("[RockTreeDetector] job %d 추론 오류: %s", job_id, e)
            return []

        detections: list[RockTreeDetection] = []
        for result in results:
            boxes = result.boxes
            if not boxes:
                continue
            for box in boxes:
                cls_id = int(box.cls[0])
                if cls_id >= len(ROCK_TREE_CLASSES):
                    continue
                class_name = ROCK_TREE_CLASSES[cls_id]
                det = RockTreeDetection(
                    class_name=class_name,
                    confidence=float(box.conf[0]),
                    x1=int(box.xyxy[0][0]),
                    y1=int(box.xyxy[0][1]),
                    x2=int(box.xyxy[0][2]),
                    y2=int(box.xyxy[0][3]),
                    mode=mode,
                )
                detections.append(det)

        # NMS 적용
        detections = _nms(detections)

        # 최소 픽셀 필터
        detections = [d for d in detections if _passes_min_pixel(d)]

        return detections

    def draw(self, frame: np.ndarray, detections: list[RockTreeDetection]) -> np.ndarray:
        """bbox + 레이블 오버레이."""
        out = frame.copy()
        for det in detections:
            color = _CLASS_COLORS.get(det.class_name, _DEFAULT_COLOR)
            cv2.rectangle(out, (det.x1, det.y1), (det.x2, det.y2), color, 2)
            label = f"{det.class_name} {det.confidence:.2f}"
            if det.mode == "night":
                label += " [IR]"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(out, (det.x1, det.y1 - th - 6), (det.x1 + tw + 4, det.y1), color, -1)
            cv2.putText(
                out, label, (det.x1 + 2, det.y1 - 4),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA,
            )
        return out

    def cleanup_job(self, job_id: int) -> None:
        """작업 종료 시 해당 job의 모델 및 상태 해제."""
        if job_id not in self._job_states:
            return
        st = self._job_states[job_id]
        if st["model"] is not None:
            try:
                import torch
                st["model"].to("cpu")
                del st["model"]
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass
        del self._job_states[job_id]
        logger.info("[RockTreeDetector] job %d 상태 해제", job_id)


# ── 싱글턴 ───────────────────────────────────────────────────────────────────
_detector: Optional[RockTreeDetector] = None


def get_rock_tree_detector() -> RockTreeDetector:
    global _detector
    if _detector is None:
        _detector = RockTreeDetector()
    return _detector
