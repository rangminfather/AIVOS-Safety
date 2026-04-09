"""
Step 21 — Hybrid 전차선(Catenary) 탐지 엔진

탐지 전략:
  - 부품류(pole/bracket/insulator/clamp): YOLOv8-seg instance segmentation
  - 접촉선(contact_wire): YOLO mask를 dilated polyline mask로 보강

모델 파일: backend/models/catenary_v4.pt 우선, v3 → v2 → v1 순으로 fallback
학습 전 fallback: 일반 YOLO로 동작하되 catenary 클래스는 빈 결과 반환
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# 클래스 ID → 이름 (학습 데이터와 동일한 순서로 유지)
CATENARY_CLASSES = ["catenary_pole", "bracket", "insulator", "clamp", "contact_wire"]

# contact_wire 마스크 팽창 커널 크기 (픽셀)
WIRE_DILATE_KERNEL = 6

# 클래스별 색상 (BGR)
_CLASS_COLORS = {
    "catenary_pole":  (56, 182, 255),   # 파랑
    "bracket":        (46, 204, 113),   # 초록
    "insulator":      (155, 89, 182),   # 보라
    "clamp":          (241, 196, 15),   # 노랑
    "contact_wire":   (0,   200, 255),  # 하늘색
}
_DEFAULT_COLOR = (200, 200, 200)


@dataclass
class CatenaryDetection:
    class_name: str
    confidence: float
    x1: int
    y1: int
    x2: int
    y2: int
    mask: Optional[np.ndarray] = field(default=None, repr=False)  # H×W bool 마스크 (있는 경우)


class CatenaryDetector:
    def __init__(self, conf_threshold: float = 0.30):
        # v4 우선, v3 → v2 → v1 순으로 fallback
        model_path = Path("models") / "catenary_v4.pt"
        if not model_path.exists():
            model_path = Path("models") / "catenary_v3.pt"
        if not model_path.exists():
            model_path = Path("models") / "catenary_v2.pt"
        if not model_path.exists():
            model_path = Path("models") / "catenary_v1.pt"
        self._ready = False

        if not model_path.exists():
            logger.warning(
                "[CatenaryDetector] 모델 없음 (catenary_v4.pt ~ v1.pt) — "
                "학습 후 배치하면 자동 활성화됩니다.",
            )
            self.model = None
        else:
            from ultralytics import YOLO
            # 버전 호환 문제(BCEDiceLoss 등)로 로딩 실패 시 이전 버전 순서로 재시도
            fallback_order = [
                model_path,
                Path("models") / "catenary_v3.pt",
                Path("models") / "catenary_v2.pt",
                Path("models") / "catenary_v1.pt",
            ]
            for path in dict.fromkeys(fallback_order):  # 중복 제거, 순서 유지
                if not path.exists():
                    continue
                try:
                    self.model = YOLO(str(path))
                    self._ready = True
                    logger.info("[CatenaryDetector] 로딩 완료: %s", path)
                    break
                except Exception as e:
                    logger.warning("[CatenaryDetector] %s 로딩 실패 (%s), 이전 버전 시도", path.name, e)
            else:
                logger.error("[CatenaryDetector] 모든 모델 로딩 실패")
                self.model = None

        self.conf = conf_threshold

    @property
    def is_ready(self) -> bool:
        return self._ready

    def infer(self, frame: np.ndarray) -> list[CatenaryDetection]:
        """
        전차선 구성 요소 탐지.
        반환: CatenaryDetection 리스트 (mask 필드 포함 가능)
        """
        if not self._ready:
            return []

        results = self.model(frame, conf=self.conf, verbose=False)
        h, w = frame.shape[:2]
        detections: list[CatenaryDetection] = []

        for result in results:
            boxes = result.boxes
            masks = result.masks  # None이면 seg 모델 아님

            for i, box in enumerate(boxes):
                cls_id = int(box.cls[0])
                class_name = self.model.names.get(cls_id, f"cls_{cls_id}")
                confidence = float(box.conf[0])

                det = CatenaryDetection(
                    class_name=class_name,
                    confidence=confidence,
                    x1=int(box.xyxy[0][0]),
                    y1=int(box.xyxy[0][1]),
                    x2=int(box.xyxy[0][2]),
                    y2=int(box.xyxy[0][3]),
                )

                # 세그멘테이션 마스크 추출
                if masks is not None and i < len(masks.data):
                    raw_mask = masks.data[i].cpu().numpy()  # 0~1 float
                    resized = cv2.resize(raw_mask, (w, h), interpolation=cv2.INTER_NEAREST)
                    binary = (resized > 0.5).astype(np.uint8)

                    # contact_wire: 얇은 선이므로 팽창 처리
                    if class_name == "contact_wire":
                        kernel = cv2.getStructuringElement(
                            cv2.MORPH_RECT, (WIRE_DILATE_KERNEL, WIRE_DILATE_KERNEL)
                        )
                        binary = cv2.dilate(binary, kernel, iterations=1)

                    det.mask = binary.astype(bool)

                detections.append(det)

        return detections

    def get_wire_mask(self, frame: np.ndarray, detections: list[CatenaryDetection]) -> np.ndarray:
        """
        contact_wire 탐지 결과를 합산한 단일 이진 마스크 반환.
        마스크가 없는 경우 bbox 영역으로 대체.
        반환: H×W uint8 (0 or 255)
        """
        h, w = frame.shape[:2]
        wire_mask = np.zeros((h, w), dtype=np.uint8)

        for det in detections:
            if det.class_name != "contact_wire":
                continue
            if det.mask is not None:
                wire_mask[det.mask] = 255
            else:
                # 마스크 없으면 bbox 안을 얇은 가로 선으로 근사
                cy = (det.y1 + det.y2) // 2
                thickness = max(2, (det.y2 - det.y1) // 2)
                cv2.line(wire_mask, (det.x1, cy), (det.x2, cy), 255, thickness)

        return wire_mask

    def draw(self, frame: np.ndarray, detections: list[CatenaryDetection]) -> np.ndarray:
        """bbox + 클래스 레이블 + 마스크 오버레이."""
        out = frame.copy()
        overlay = out.copy()

        for det in detections:
            color = _CLASS_COLORS.get(det.class_name, _DEFAULT_COLOR)

            # 마스크 반투명 채우기
            if det.mask is not None:
                overlay[det.mask] = color

            # bbox
            cv2.rectangle(out, (det.x1, det.y1), (det.x2, det.y2), color, 2)

            label = f"{det.class_name} {det.confidence:.2f}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(out, (det.x1, det.y1 - th - 6), (det.x1 + tw + 4, det.y1), color, -1)
            cv2.putText(out, label, (det.x1 + 2, det.y1 - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

        cv2.addWeighted(overlay, 0.35, out, 0.65, 0, out)
        return out


# ── 싱글턴 ───────────────────────────────────────────────────────────────────
_detector: Optional[CatenaryDetector] = None


def get_catenary_detector() -> CatenaryDetector:
    global _detector
    if _detector is None:
        _detector = CatenaryDetector()
    return _detector
