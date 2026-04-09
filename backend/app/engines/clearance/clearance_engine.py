"""
Step 24 — Clearance(이격거리) 판정 엔진

전차선 마스크 ↔ 식생 마스크 픽셀 최소거리 계산 → 위험 등급 분류.

등급:
  CONTACT  : 접촉 (distance = 0px)
  CRITICAL : 임박 (0 < d ≤ D1)
  WARNING  : 근접 (D1 < d ≤ D2)
  SAFE     : 안전 (d > D2)

D1, D2 기본값은 픽셀 기준. 실측 거리(미터) 변환은 px_per_meter 보정 후 가능.
"""

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# 실거리 기준 임계값 (미터) — px_per_meter 보정 시 사용
D1_M = 0.30  # CRITICAL 경계: 30cm 이내
D2_M = 1.00  # WARNING  경계: 1m 이내

# 보정값 없을 때 픽셀 기준 fallback
D1_PX = 30
D2_PX = 80


class ClearanceLevel(str, Enum):
    CONTACT  = "CONTACT"   # 접촉 (최고위험)
    CRITICAL = "CRITICAL"  # 임박
    WARNING  = "WARNING"   # 근접
    SAFE     = "SAFE"      # 안전


# 등급별 BGR 색상 (스트림 오버레이용)
LEVEL_COLORS = {
    ClearanceLevel.CONTACT:  (0,   0,   255),  # 빨강
    ClearanceLevel.CRITICAL: (0,   80,  255),  # 주황
    ClearanceLevel.WARNING:  (0,   200, 255),  # 노랑
    ClearanceLevel.SAFE:     (0,   220,  60),  # 초록
}


@dataclass
class ClearanceResult:
    level: ClearanceLevel
    min_distance_px: float          # 픽셀 단위 최소 이격거리
    min_distance_m: Optional[float] # 미터 변환 (px_per_meter 미제공 시 None)
    has_vegetation: bool
    has_wire: bool


def compute_clearance(
    wire_mask: np.ndarray,
    veg_mask: np.ndarray,
    px_per_meter: Optional[float] = None,
) -> ClearanceResult:
    """
    전차선 마스크와 식생 마스크 간 최소 이격거리를 계산해 위험 등급 반환.

    wire_mask: H×W uint8 (0 or 255) — 전차선(접촉선) 마스크
    veg_mask:  H×W uint8 (0 or 255) — 식생 마스크
    px_per_meter: 카메라 캘리브레이션값 (1m당 픽셀). 있으면 실거리 기준 임계값 사용.
    """
    # 캘리브레이션 있으면 실거리(m) → px 변환, 없으면 픽셀 기본값
    if px_per_meter and px_per_meter > 0:
        d1 = D1_M * px_per_meter
        d2 = D2_M * px_per_meter
    else:
        d1 = D1_PX
        d2 = D2_PX
    has_wire = bool(wire_mask.any())
    has_veg = bool(veg_mask.any())

    if not has_wire or not has_veg:
        # 한쪽이 없으면 거리 측정 불가 → SAFE
        return ClearanceResult(
            level=ClearanceLevel.SAFE,
            min_distance_px=float("inf"),
            min_distance_m=None,
            has_vegetation=has_veg,
            has_wire=has_wire,
        )

    # 접촉 여부 빠른 체크
    overlap = cv2.bitwise_and(wire_mask, veg_mask)
    if overlap.any():
        dist_m = 0.0 / px_per_meter if px_per_meter else None
        return ClearanceResult(
            level=ClearanceLevel.CONTACT,
            min_distance_px=0.0,
            min_distance_m=dist_m,
            has_vegetation=True,
            has_wire=True,
        )

    # distanceTransform: 전차선 마스크 외부에서 최소거리 계산
    # wire_inv: 전차선이 없는 영역 = 255
    wire_inv = cv2.bitwise_not(wire_mask)
    dist_map = cv2.distanceTransform(wire_inv, cv2.DIST_L2, 5)

    # 식생 픽셀에서의 거리값만 추출
    veg_pixels = dist_map[veg_mask > 0]
    min_dist = float(veg_pixels.min())

    # 등급 분류
    if min_dist <= 0:
        level = ClearanceLevel.CONTACT
    elif min_dist <= d1:
        level = ClearanceLevel.CRITICAL
    elif min_dist <= d2:
        level = ClearanceLevel.WARNING
    else:
        level = ClearanceLevel.SAFE

    dist_m = min_dist / px_per_meter if px_per_meter else None

    return ClearanceResult(
        level=level,
        min_distance_px=min_dist,
        min_distance_m=dist_m,
        has_vegetation=True,
        has_wire=True,
    )


def draw_clearance_hud(frame: np.ndarray, result: ClearanceResult) -> np.ndarray:
    """
    프레임 좌상단에 Clearance 등급 HUD 오버레이.
    """
    out = frame.copy()
    color = LEVEL_COLORS[result.level]

    # 배경 박스
    h, w = out.shape[:2]
    box_h = 52
    cv2.rectangle(out, (0, 0), (320, box_h), (20, 20, 20), -1)
    cv2.rectangle(out, (0, 0), (320, box_h), color, 2)

    # 등급 텍스트
    label = f"Clearance: {result.level.value}"
    cv2.putText(out, label, (10, 24),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)

    # 거리 텍스트
    if result.min_distance_px == float("inf"):
        dist_text = "No vegetation detected"
    elif result.min_distance_m is not None:
        dist_text = f"Min gap: {result.min_distance_m:.2f} m"
    else:
        dist_text = f"Min gap: {result.min_distance_px:.0f} px"

    cv2.putText(out, dist_text, (10, 44),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1, cv2.LINE_AA)

    return out
