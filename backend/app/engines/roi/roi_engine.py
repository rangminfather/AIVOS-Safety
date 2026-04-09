"""
ROI 침범 판정 엔진

- polygon_points: 정규화 좌표 [[x,y],...] (0.0~1.0)
- bbox: Detection의 픽셀 좌표 → 정규화 후 판정
- 판정 방식: bbox 중심점이 polygon 내부에 있으면 침범
"""

import json
from typing import Optional

import cv2
import numpy as np

from app.engines.detection.yolo_detector import Detection


def _load_points(polygon_json: str) -> list[tuple[float, float]]:
    pts = json.loads(polygon_json)
    return [(float(p[0]), float(p[1])) for p in pts]


def point_in_polygon(px: float, py: float, polygon: list[tuple[float, float]]) -> bool:
    """Ray casting 알고리즘으로 점이 다각형 내부인지 판정."""
    pts = np.array(polygon, dtype=np.float32)
    result = cv2.pointPolygonTest(pts, (px, py), False)
    return result >= 0


def check_intrusions(
    detections: list[Detection],
    polygon_json: str,
    frame_width: int,
    frame_height: int,
) -> list[Detection]:
    """bbox 중심점이 ROI polygon 안에 있는 탐지 결과만 반환."""
    if not detections:
        return []

    polygon = _load_points(polygon_json)
    if len(polygon) < 3:
        return []

    intruders: list[Detection] = []
    for det in detections:
        # bbox 중심점을 정규화 좌표로 변환
        cx = ((det.x1 + det.x2) / 2) / frame_width
        cy = ((det.y1 + det.y2) / 2) / frame_height
        if point_in_polygon(cx, cy, polygon):
            intruders.append(det)

    return intruders


def draw_roi(
    frame: np.ndarray,
    polygon_json: str,
    label: str = "ROI",
    color: tuple = (0, 255, 255),
) -> np.ndarray:
    """프레임에 ROI polygon을 그린다. (정규화 좌표 → 픽셀 좌표 변환)"""
    h, w = frame.shape[:2]
    polygon = _load_points(polygon_json)
    pts = np.array(
        [(int(x * w), int(y * h)) for x, y in polygon], dtype=np.int32
    )
    cv2.polylines(frame, [pts], isClosed=True, color=color, thickness=2)
    # 반투명 채우기
    overlay = frame.copy()
    cv2.fillPoly(overlay, [pts], color)
    cv2.addWeighted(overlay, 0.15, frame, 0.85, 0, frame)
    # 레이블
    if len(pts) > 0:
        cv2.putText(frame, label, tuple(pts[0]),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 1, cv2.LINE_AA)
    return frame
