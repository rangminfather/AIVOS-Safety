"""
Step 23 — 식생(Vegetation) 세그멘테이션 엔진

탐지 전략:
  - YOLOv8s-seg 기반 픽셀 단위 세그멘테이션
  - 클래스: low_vegetation (초지/수풀), high_vegetation (수목/교목)
  - ROI 크롭 후 추론 → 원본 좌표로 역변환 (작은 식생 탐지율 향상)

모델 파일: backend/models/vegetation_v4.pt 우선, v3 → v2 → v1 순으로 fallback
학습 전 fallback: 빈 결과 반환
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)

VEGETATION_CLASSES = ["low_vegetation", "high_vegetation"]

# VEPL 모델 클래스명 → 내부 클래스명 매핑 (vegetation_v4는 VEPL 기반)
_CLASS_ALIAS = {
    "vegetation":       "low_vegetation",
    "low_vegetation":   "low_vegetation",
    "high_vegetation":  "high_vegetation",
}
# power_line 등 비식생 클래스는 매핑에 없으면 자동 필터링됨

# 클래스별 색상 (BGR)
_CLASS_COLORS = {
    "low_vegetation":  (0, 200, 80),    # 연초록
    "high_vegetation": (0, 120, 40),    # 진초록
}
_DEFAULT_COLOR = (0, 180, 60)

# ROI 크롭 시 최소 영역 크기 (너무 작은 ROI는 크롭하지 않음)
MIN_ROI_AREA = 100 * 100  # px²


@dataclass
class VegetationDetection:
    class_name: str       # "low_vegetation" | "high_vegetation"
    confidence: float
    x1: int               # 원본 프레임 좌표
    y1: int
    x2: int
    y2: int
    mask: Optional[np.ndarray] = field(default=None, repr=False)  # H×W bool, 원본 프레임 크기


class VegetationDetector:
    def __init__(self, conf_threshold: float = 0.30):
        # v4 우선, v3 → v2 → v1 순으로 fallback
        model_path = Path("models") / "vegetation_v4.pt"
        if not model_path.exists():
            model_path = Path("models") / "vegetation_v3.pt"
        if not model_path.exists():
            model_path = Path("models") / "vegetation_v2.pt"
        if not model_path.exists():
            model_path = Path("models") / "vegetation_v1.pt"
        self._ready = False

        if not model_path.exists():
            logger.warning(
                "[VegetationDetector] 모델 없음 (vegetation_v4.pt ~ v1.pt) — "
                "학습 후 배치하면 자동 활성화됩니다.",
            )
            self.model = None
        else:
            try:
                from ultralytics import YOLO
                self.model = YOLO(str(model_path))
                self._ready = True
                logger.info("[VegetationDetector] 로딩 완료: %s", model_path)
            except Exception as e:
                logger.error("[VegetationDetector] 모델 로딩 실패: %s", e)
                self.model = None

        self.conf = conf_threshold

    @property
    def is_ready(self) -> bool:
        return self._ready

    def infer(
        self,
        frame: np.ndarray,
        roi_polygon: Optional[list] = None,
    ) -> list[VegetationDetection]:
        """
        식생 세그멘테이션 추론.

        roi_polygon: 정규화 좌표 [[x,y], ...] 리스트.
            주어지면 ROI 바운딩박스로 크롭 후 추론 → 원본 좌표로 역변환.
            None이면 전체 프레임 추론.
        """
        if not self._ready:
            return []

        h, w = frame.shape[:2]
        crop_offset = (0, 0)

        if roi_polygon:
            infer_frame, crop_offset = self._crop_roi(frame, roi_polygon, w, h)
        else:
            infer_frame = frame

        results = self.model(infer_frame, conf=self.conf, verbose=False)
        detections: list[VegetationDetection] = []
        cx_off, cy_off = crop_offset
        ih, iw = infer_frame.shape[:2]

        for result in results:
            boxes = result.boxes
            masks = result.masks

            for i, box in enumerate(boxes):
                cls_id = int(box.cls[0])
                raw_name = self.model.names.get(cls_id, f"cls_{cls_id}")
                class_name = _CLASS_ALIAS.get(raw_name)
                if class_name is None:
                    continue  # 비식생 클래스(power_line 등) 필터링
                confidence = float(box.conf[0])

                # 크롭 좌표 → 원본 좌표 역변환
                x1 = int(box.xyxy[0][0]) + cx_off
                y1 = int(box.xyxy[0][1]) + cy_off
                x2 = int(box.xyxy[0][2]) + cx_off
                y2 = int(box.xyxy[0][3]) + cy_off

                det = VegetationDetection(
                    class_name=class_name,
                    confidence=confidence,
                    x1=x1, y1=y1, x2=x2, y2=y2,
                )

                if masks is not None and i < len(masks.data):
                    raw_mask = masks.data[i].cpu().numpy()
                    resized = cv2.resize(raw_mask, (iw, ih), interpolation=cv2.INTER_NEAREST)
                    binary = (resized > 0.5).astype(np.uint8)

                    # 원본 프레임 크기 마스크로 복원
                    full_mask = np.zeros((h, w), dtype=np.uint8)
                    y2c = min(cy_off + ih, h)
                    x2c = min(cx_off + iw, w)
                    full_mask[cy_off:y2c, cx_off:x2c] = binary[:y2c - cy_off, :x2c - cx_off]
                    det.mask = full_mask.astype(bool)

                detections.append(det)

        return detections

    def get_vegetation_mask(
        self,
        frame: np.ndarray,
        detections: list[VegetationDetection],
    ) -> np.ndarray:
        """
        모든 식생 탐지 결과를 합산한 단일 이진 마스크 반환.
        반환: H×W uint8 (0 or 255)
        """
        h, w = frame.shape[:2]
        veg_mask = np.zeros((h, w), dtype=np.uint8)

        for det in detections:
            if det.mask is not None:
                veg_mask[det.mask] = 255
            else:
                veg_mask[det.y1:det.y2, det.x1:det.x2] = 255

        return veg_mask

    def draw(self, frame: np.ndarray, detections: list[VegetationDetection]) -> np.ndarray:
        """마스크 반투명 오버레이 + bbox + 레이블."""
        out = frame.copy()
        overlay = out.copy()

        for det in detections:
            color = _CLASS_COLORS.get(det.class_name, _DEFAULT_COLOR)

            if det.mask is not None:
                overlay[det.mask] = color

            cv2.rectangle(out, (det.x1, det.y1), (det.x2, det.y2), color, 2)
            label = f"{det.class_name} {det.confidence:.2f}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(out, (det.x1, det.y1 - th - 6), (det.x1 + tw + 4, det.y1), color, -1)
            cv2.putText(out, label, (det.x1 + 2, det.y1 - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

        cv2.addWeighted(overlay, 0.40, out, 0.60, 0, out)
        return out

    # ── private ──────────────────────────────────────────────────────────────

    @staticmethod
    def _crop_roi(
        frame: np.ndarray,
        roi_polygon: list,
        w: int,
        h: int,
    ) -> tuple[np.ndarray, tuple[int, int]]:
        """ROI 폴리곤의 바운딩박스로 프레임 크롭. (크롭 이미지, (x_offset, y_offset)) 반환."""
        pts = np.array([[int(x * w), int(y * h)] for x, y in roi_polygon], dtype=np.int32)
        rx, ry, rw, rh = cv2.boundingRect(pts)

        # 경계 클램프
        rx, ry = max(0, rx), max(0, ry)
        rw = min(rw, w - rx)
        rh = min(rh, h - ry)

        if rw * rh < MIN_ROI_AREA:
            return frame, (0, 0)

        cropped = frame[ry:ry + rh, rx:rx + rw]
        return cropped, (rx, ry)


# ── 싱글턴 ───────────────────────────────────────────────────────────────────
_detector: Optional[VegetationDetector] = None


def get_vegetation_detector() -> VegetationDetector:
    global _detector
    if _detector is None:
        _detector = VegetationDetector()
    return _detector
