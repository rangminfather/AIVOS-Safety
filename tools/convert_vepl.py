"""
VEPL 데이터셋 변환 도구.
PNG semantic mask → YOLO segmentation 포맷으로 변환.

VEPL 마스크 색상 정의:
  vegetation  : (0, 128, 0)  초록
  power_line  : (128, 128, 128) 회색
  background  : (0, 0, 0)   검정 (라벨 없음)

YOLO-seg 출력 형식:
  class_id cx cy x1 y1 x2 y2 ... (정규화 좌표, 0~1)

사용법:
    python tools/convert_vepl.py
    python tools/convert_vepl.py --split 0.8   # train 80%, val 20%
"""

import argparse
import random
import shutil
from pathlib import Path

import cv2
import numpy as np

VEPL_DIR = Path(__file__).parent.parent / "datasets" / "vepl" / "TESELLATED_WITHOUT_AUGMENTATION"
OUTPUT_DIR = Path(__file__).parent.parent / "datasets" / "vepl_yolo"

# VEPL 실제 마스크 색상 (BGR) → YOLO 클래스 ID
# 확인된 값: vegetation=[0,255,0], power_line=[110,110,110], background=[0,0,0]
COLOR_MAP = {
    (0, 255, 0): 0,         # vegetation (BGR 순수 초록)
    (110, 110, 110): 1,     # power_line (BGR 회색)
}
CLASS_NAMES = ["vegetation", "power_line"]

MIN_CONTOUR_AREA = 50  # 너무 작은 노이즈 컨투어 제거


def mask_to_yolo_segments(mask: np.ndarray, class_id: int, h: int, w: int) -> list[str]:
    """단일 클래스 마스크 → YOLO seg 라인들 반환."""
    lines = []
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for cnt in contours:
        if cv2.contourArea(cnt) < MIN_CONTOUR_AREA:
            continue
        # 컨투어를 단순화 (Douglas-Peucker)
        epsilon = 0.005 * cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, epsilon, True)
        if len(approx) < 3:
            continue
        pts = approx.reshape(-1, 2)
        coords = " ".join(f"{x/w:.6f} {y/h:.6f}" for x, y in pts)
        lines.append(f"{class_id} {coords}")
    return lines


def convert_image(img_path: Path, mask_path: Path, label_out: Path):
    """이미지 1장 변환."""
    mask_bgr = cv2.imread(str(mask_path))
    if mask_bgr is None:
        return False

    h, w = mask_bgr.shape[:2]
    all_lines = []

    for (b, g, r), class_id in COLOR_MAP.items():
        # 색상 매칭 마스크 생성 (BGR)
        color_mask = cv2.inRange(mask_bgr, np.array([b, g, r]), np.array([b, g, r]))
        lines = mask_to_yolo_segments(color_mask, class_id, h, w)
        all_lines.extend(lines)

    if not all_lines:
        return False  # 유효 객체 없는 이미지 스킵

    label_out.write_text("\n".join(all_lines), encoding="utf-8")
    return True


def find_pairs(vepl_dir: Path):
    """VEPL 실제 구조: RGB/ + MASK/ 하위 폴더, 동일한 파일명(숫자.png)."""
    img_dir = vepl_dir / "RGB"
    mask_dir = vepl_dir / "MASK"

    if not img_dir.exists() or not mask_dir.exists():
        print(f"[ERROR] RGB/ 또는 MASK/ 폴더 없음: {vepl_dir}")
        return []

    pairs = []
    for img in sorted(img_dir.glob("*.png"), key=lambda p: int(p.stem) if p.stem.isdigit() else 0):
        mask = mask_dir / img.name
        if mask.exists():
            pairs.append((img, mask))

    return pairs


def main():
    parser = argparse.ArgumentParser(description="VEPL PNG mask → YOLO-seg 변환")
    parser.add_argument("--split", type=float, default=0.85, help="train 비율, 기본값 0.85")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    pairs = find_pairs(VEPL_DIR)
    if not pairs:
        print(f"[ERROR] 이미지-마스크 쌍 없음: {VEPL_DIR}")
        print("먼저 python tools/download_vepl.py 실행 후 다시 시도")
        return

    print(f"발견된 쌍: {len(pairs)}개")

    # train/val 분할
    random.seed(args.seed)
    random.shuffle(pairs)
    n_train = int(len(pairs) * args.split)
    splits = {"train": pairs[:n_train], "val": pairs[n_train:]}

    # 출력 폴더 생성
    for split in splits:
        (OUTPUT_DIR / split / "images").mkdir(parents=True, exist_ok=True)
        (OUTPUT_DIR / split / "labels").mkdir(parents=True, exist_ok=True)

    converted = {"train": 0, "val": 0}
    skipped = 0

    for split, split_pairs in splits.items():
        for img_path, mask_path in split_pairs:
            label_out = OUTPUT_DIR / split / "labels" / (img_path.stem + ".txt")
            ok = convert_image(img_path, mask_path, label_out)
            if ok:
                shutil.copy2(img_path, OUTPUT_DIR / split / "images" / img_path.name)
                converted[split] += 1
            else:
                skipped += 1

    # data.yaml 생성
    yaml_path = OUTPUT_DIR / "data.yaml"
    yaml_path.write_text(
        f"path: {OUTPUT_DIR.as_posix()}\n"
        f"train: train/images\n"
        f"val: val/images\n"
        f"nc: {len(CLASS_NAMES)}\n"
        f"names: {CLASS_NAMES}\n",
        encoding="utf-8",
    )

    print(f"\n변환 완료:")
    print(f"  train: {converted['train']}장")
    print(f"  val:   {converted['val']}장")
    print(f"  스킵 (유효 객체 없음): {skipped}장")
    print(f"  출력: {OUTPUT_DIR}")
    print(f"  data.yaml: {yaml_path}")
    print(f"\n다음 단계: python tools/train_vegetation.py")


if __name__ == "__main__":
    main()
