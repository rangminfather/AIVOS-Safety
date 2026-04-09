"""
Step 18 — 야간 모드 CLAHE 전처리

apply_clahe(frame) → 대비 향상된 frame

LAB 색공간의 L(밝기) 채널에만 CLAHE를 적용해
색상 왜곡 없이 저조도 영상의 대비를 높인다.
"""

import cv2
import numpy as np

# CLAHE 인스턴스 재사용 (매 프레임 생성 비용 절감)
_clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))


def apply_clahe(frame: np.ndarray) -> np.ndarray:
    """
    CLAHE(Contrast Limited Adaptive Histogram Equalization) 대비 향상.

    Parameters
    ----------
    frame : np.ndarray
        BGR 프레임

    Returns
    -------
    np.ndarray
        대비 향상된 BGR 프레임 (원본 불변)
    """
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l_enhanced = _clahe.apply(l)
    lab_enhanced = cv2.merge([l_enhanced, a, b])
    enhanced = cv2.cvtColor(lab_enhanced, cv2.COLOR_LAB2BGR)

    return enhanced
