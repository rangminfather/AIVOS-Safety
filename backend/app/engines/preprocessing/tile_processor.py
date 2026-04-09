"""
Step 20 — 고해상도 타일링 추론

tile_infer(frame, detector, person_conf) → list[Detection]

흐름:
  1. 프레임을 TILE_COLS × TILE_ROWS 격자로 분할 (10% 오버랩)
  2. 각 타일에 YOLO 추론
  3. bbox 좌표를 원본 프레임 기준으로 변환
  4. NMS(Non-Maximum Suppression)로 경계 중복 제거
"""

import numpy as np
from app.engines.detection.yolo_detector import Detection, YoloDetector

TILE_COLS = 2
TILE_ROWS = 2
OVERLAP   = 0.10   # 타일 간 겹침 비율 (경계 객체 미탐 방지)
NMS_IOU   = 0.50   # 중복 제거 IoU 임계값


def _iou(a: Detection, b: Detection) -> float:
    """두 Detection의 IoU 계산."""
    ix1 = max(a.x1, b.x1)
    iy1 = max(a.y1, b.y1)
    ix2 = min(a.x2, b.x2)
    iy2 = min(a.y2, b.y2)

    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    if inter == 0:
        return 0.0

    area_a = (a.x2 - a.x1) * (a.y2 - a.y1)
    area_b = (b.x2 - b.x1) * (b.y2 - b.y1)
    return inter / (area_a + area_b - inter)


def _nms(detections: list[Detection], iou_threshold: float) -> list[Detection]:
    """신뢰도 내림차순 정렬 후 IoU 기반 중복 제거."""
    sorted_dets = sorted(detections, key=lambda d: d.confidence, reverse=True)
    kept: list[Detection] = []
    for det in sorted_dets:
        # 같은 클래스 내에서만 중복 제거
        if any(
            kept_det.class_name == det.class_name and _iou(kept_det, det) > iou_threshold
            for kept_det in kept
        ):
            continue
        kept.append(det)
    return kept


def tile_infer(
    frame: np.ndarray,
    detector: YoloDetector,
    person_conf: float | None = None,
) -> list[Detection]:
    """
    타일 분할 추론. 소형 객체 탐지율을 높이기 위해
    프레임을 격자로 나눠 각각 추론 후 좌표 변환 + NMS 통합.
    """
    h, w = frame.shape[:2]

    tile_w = int(w / TILE_COLS)
    tile_h = int(h / TILE_ROWS)
    overlap_x = int(tile_w * OVERLAP)
    overlap_y = int(tile_h * OVERLAP)

    all_detections: list[Detection] = []

    for row in range(TILE_ROWS):
        for col in range(TILE_COLS):
            # 타일 좌표 (오버랩 포함)
            x1 = max(0, col * tile_w - overlap_x)
            y1 = max(0, row * tile_h - overlap_y)
            x2 = min(w, (col + 1) * tile_w + overlap_x)
            y2 = min(h, (row + 1) * tile_h + overlap_y)

            tile = frame[y1:y2, x1:x2]
            tile_dets = detector.infer(tile, person_conf=person_conf)

            # 타일 내 좌표 → 원본 프레임 좌표로 변환
            for det in tile_dets:
                all_detections.append(Detection(
                    class_name=det.class_name,
                    confidence=det.confidence,
                    x1=det.x1 + x1,
                    y1=det.y1 + y1,
                    x2=det.x2 + x1,
                    y2=det.y2 + y1,
                ))

    return _nms(all_detections, NMS_IOU)
