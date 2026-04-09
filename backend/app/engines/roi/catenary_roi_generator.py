"""
Step 22 — 자동 ROI 생성 엔진

전차선 탐지 결과 → ROI 제안 폴리곤 자동 생성.

전략:
  1. 모든 전차선 관련 탐지(bbox + wire mask)의 envelope 계산
  2. 상·하·좌·우 buffer 추가 (기본 15% 상하, 2% 좌우)
  3. 정규화 좌표(0~1)로 반환 → 기존 ROIConfig 포맷과 호환

연속 N프레임 탐지 시 "안정" 판정 → 자동 확정 대상 표시
"""

import json
import logging
from typing import Optional

import cv2
import numpy as np

from app.engines.detection.catenary_detector import CatenaryDetection

logger = logging.getLogger(__name__)

# ROI 버퍼 비율 (전차선 bbox 기준)
BUFFER_VERTICAL = 0.15    # 상하 각 15%
BUFFER_HORIZONTAL = 0.02  # 좌우 각 2%

# 연속 탐지 프레임 수 기준 (안정 판정)
STABLE_FRAME_COUNT = 20   # 10fps 기준 2초


def generate_roi_proposal(
    detections: list[CatenaryDetection],
    wire_mask: Optional[np.ndarray],
    frame_w: int,
    frame_h: int,
) -> Optional[list[list[float]]]:
    """
    전차선 탐지 → ROI 폴리곤 제안.

    반환: [[x, y], ...] 정규화 좌표 (0~1), 탐지 없으면 None
    """
    if not detections:
        return None

    # 모든 전차선 bbox envelope 계산
    x_min = min(d.x1 for d in detections)
    x_max = max(d.x2 for d in detections)
    y_min = min(d.y1 for d in detections)
    y_max = max(d.y2 for d in detections)

    # wire_mask가 있으면 마스크 범위도 포함
    if wire_mask is not None and wire_mask.any():
        ys, xs = np.where(wire_mask > 0)
        x_min = min(x_min, int(xs.min()))
        x_max = max(x_max, int(xs.max()))
        y_min = min(y_min, int(ys.min()))
        y_max = max(y_max, int(ys.max()))

    # buffer 적용
    buf_h = int((y_max - y_min) * BUFFER_VERTICAL + frame_h * 0.03)
    buf_w = int(frame_w * BUFFER_HORIZONTAL)

    rx1 = max(0, x_min - buf_w)
    ry1 = max(0, y_min - buf_h)
    rx2 = min(frame_w, x_max + buf_w)
    ry2 = min(frame_h, y_max + buf_h)

    # 너무 작은 ROI는 무시
    if (rx2 - rx1) * (ry2 - ry1) < 50 * 50:
        return None

    polygon = [
        [rx1 / frame_w, ry1 / frame_h],
        [rx2 / frame_w, ry1 / frame_h],
        [rx2 / frame_w, ry2 / frame_h],
        [rx1 / frame_w, ry2 / frame_h],
    ]
    return polygon


def compute_confidence(detections: list[CatenaryDetection]) -> float:
    """탐지 신뢰도 평균."""
    if not detections:
        return 0.0
    return sum(d.confidence for d in detections) / len(detections)


def is_stable(frame_count: int) -> bool:
    """연속 탐지 프레임 수 기반 안정 판정."""
    return frame_count >= STABLE_FRAME_COUNT


def draw_proposal(
    frame: np.ndarray,
    polygon: list[list[float]],
    confirmed: bool = False,
) -> np.ndarray:
    """
    ROI 제안을 프레임에 오버레이.
    confirmed=False: 노랑 점선 (제안 중)
    confirmed=True:  초록 실선 (확정)
    """
    h, w = frame.shape[:2]
    pts = np.array([[int(x * w), int(y * h)] for x, y in polygon], dtype=np.int32)

    out = frame.copy()
    color = (0, 220, 0) if confirmed else (0, 220, 255)
    thickness = 2

    if confirmed:
        cv2.polylines(out, [pts], isClosed=True, color=color, thickness=thickness)
    else:
        # 점선 효과: 선분을 짧게 나눠서 그림
        n = len(pts)
        for i in range(n):
            p1 = tuple(pts[i])
            p2 = tuple(pts[(i + 1) % n])
            _draw_dashed_line(out, p1, p2, color, thickness, dash_length=12)

    # 레이블
    label = "ROI Confirmed" if confirmed else "ROI Proposal (AI)"
    cv2.putText(out, label, (pts[:, 0].min(), pts[:, 1].min() - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1, cv2.LINE_AA)

    # 반투명 채우기
    overlay = out.copy()
    fill_color = (0, 180, 0) if confirmed else (0, 180, 200)
    cv2.fillPoly(overlay, [pts], fill_color)
    cv2.addWeighted(overlay, 0.10, out, 0.90, 0, out)

    return out


def _draw_dashed_line(img, p1, p2, color, thickness, dash_length=10):
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    length = max(1, int((dx ** 2 + dy ** 2) ** 0.5))
    steps = length // (dash_length * 2)
    for i in range(steps + 1):
        start_t = (i * 2 * dash_length) / length
        end_t = min(((i * 2 + 1) * dash_length) / length, 1.0)
        sx = int(p1[0] + dx * start_t)
        sy = int(p1[1] + dy * start_t)
        ex = int(p1[0] + dx * end_t)
        ey = int(p1[1] + dy * end_t)
        cv2.line(img, (sx, sy), (ex, ey), color, thickness)
