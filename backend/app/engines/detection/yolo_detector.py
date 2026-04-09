"""
Step 11 — YOLO 객체 탐지

YoloDetector:
  - 모델 로딩 (최초 1회, 이후 싱글턴 재사용)
  - infer(frame) → list[Detection]
  - draw(frame, detections) → overlay된 frame 반환

기본 모델: yolov8n.pt (ultralytics 자동 다운로드 또는 backend/models/ 에서 로드)
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from ultralytics import YOLO

logger = logging.getLogger(__name__)

# 클래스별 색상 (BGR)
_PALETTE = [
    (56, 182, 255),   # 파랑
    (46, 204, 113),   # 초록
    (231, 76,  60),   # 빨강
    (155, 89, 182),   # 보라
    (241, 196, 15),   # 노랑
    (26,  188, 156),  # 민트
    (230, 126, 34),   # 주황
    (52,  73,  94),   # 남색
]


@dataclass
class Detection:
    class_name: str
    confidence: float
    x1: int
    y1: int
    x2: int
    y2: int


class YoloDetector:
    def __init__(self, model_path: str = "yolov8n.pt", conf_threshold: float = 0.25):
        """
        model_path: ultralytics 모델명(yolov8n.pt 등) 또는 backend/models/ 내 파일명
        conf_threshold: 탐지 최소 신뢰도
        """
        # backend/models/ 아래에 파일이 있으면 그걸 우선 사용
        local = Path("models") / model_path
        path = str(local) if local.exists() else model_path

        logger.info(f"[YOLO] 모델 로딩: {path}")
        self.model = YOLO(path)
        self.conf = conf_threshold
        logger.info(f"[YOLO] 로딩 완료 — 클래스 수: {len(self.model.names)}")

    def infer(self, frame: np.ndarray, person_conf: float | None = None) -> list[Detection]:
        """
        동기 추론. run_in_executor 안에서 호출한다.

        person_conf: person 클래스에 적용할 별도 신뢰도 임계값.
            None이면 self.conf 단일 임계값 사용.
            값이 주어지면 추론은 min(self.conf, person_conf)로 수행하고,
            이후 각 클래스에 맞는 임계값으로 필터링한다.
            → person 클래스는 person_conf 이상, 나머지는 self.conf 이상만 유지.
        """
        effective_conf = min(self.conf, person_conf) if person_conf is not None else self.conf
        results = self.model(frame, conf=effective_conf, verbose=False)
        detections: list[Detection] = []

        for result in results:
            for box in result.boxes:
                cls_id = int(box.cls[0])
                class_name = self.model.names[cls_id]
                confidence = float(box.conf[0])

                # person_focus: person 이외 클래스는 기본 임계값 재적용
                threshold = person_conf if (person_conf is not None and class_name == "person") else self.conf
                if confidence < threshold:
                    continue

                detections.append(Detection(
                    class_name=class_name,
                    confidence=confidence,
                    x1=int(box.xyxy[0][0]),
                    y1=int(box.xyxy[0][1]),
                    x2=int(box.xyxy[0][2]),
                    y2=int(box.xyxy[0][3]),
                ))
        return detections

    def draw(self, frame: np.ndarray, detections: list[Detection]) -> np.ndarray:
        """프레임에 bbox + 레이블을 그려서 반환 (원본 수정 없이 복사본 반환)."""
        out = frame.copy()
        for det in detections:
            color = _PALETTE[hash(det.class_name) % len(_PALETTE)]
            cv2.rectangle(out, (det.x1, det.y1), (det.x2, det.y2), color, 2)

            label = f"{det.class_name} {det.confidence:.2f}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
            # 레이블 배경
            cv2.rectangle(out, (det.x1, det.y1 - th - 6), (det.x1 + tw + 4, det.y1), color, -1)
            cv2.putText(out, label, (det.x1 + 2, det.y1 - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
        return out


# ── 앱 전역 싱글턴 ───────────────────────────────────────────────────────────
# video_ingest.py 에서 import 해서 사용
_detector: Optional[YoloDetector] = None


def get_detector() -> YoloDetector:
    global _detector
    if _detector is None:
        _detector = YoloDetector()
    return _detector
