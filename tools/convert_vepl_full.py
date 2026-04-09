"""
VEPL 전체 데이터 변환 — WITHOUT + GEOMETRIC + SPECTRAL 증강 포함
기존 convert_vepl.py는 532장만 처리했으나, 이 스크립트는 총 ~7,980장 처리.

출력: datasets/vepl_yolo_full/ (train/val 분할)
"""

import random
import shutil
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).parent.parent
VEPL_DIR = ROOT / "datasets" / "vepl"
OUTPUT_DIR = ROOT / "datasets" / "vepl_yolo_full"

SUBSETS = [
    "TESELLATED_WITHOUT_AUGMENTATION",
    "TESELLATED_WITH_GEOMETRIC_AUGMENTATION",
    "TESELLATED_WITH_SPECTRAL_AUGMENTATION",
]

# 마스크 색상 (BGR) → YOLO 클래스 ID
COLOR_MAP = {
    (0, 255, 0): 0,        # vegetation
    (110, 110, 110): 1,    # power_line
}
CLASS_NAMES = ["vegetation", "power_line"]
MIN_CONTOUR_AREA = 50


def mask_to_yolo_segments(mask: np.ndarray, class_id: int, h: int, w: int) -> list[str]:
    lines = []
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for cnt in contours:
        if cv2.contourArea(cnt) < MIN_CONTOUR_AREA:
            continue
        eps = 0.005 * cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, eps, True)
        if len(approx) < 3:
            continue
        pts = approx.reshape(-1, 2)
        coords = " ".join(f"{x/w:.6f} {y/h:.6f}" for x, y in pts)
        lines.append(f"{class_id} {coords}")
    return lines


def collect_all_pairs() -> list[tuple[Path, Path, str]]:
    """(img, mask, prefix) 튜플 목록 반환."""
    all_pairs = []
    for subset in SUBSETS:
        rgb_dir = VEPL_DIR / subset / "RGB"
        mask_dir = VEPL_DIR / subset / "MASK"
        if not rgb_dir.exists() or not mask_dir.exists():
            print(f"  [SKIP] {subset}")
            continue
        prefix = subset.split("_WITH_")[1][:3].lower() if "_WITH_" in subset else "base"
        imgs = sorted(rgb_dir.glob("*.png"), key=lambda p: int(p.stem) if p.stem.isdigit() else 0)
        count = 0
        for img in imgs:
            mask = mask_dir / img.name
            if mask.exists():
                all_pairs.append((img, mask, prefix))
                count += 1
        print(f"  {subset}: {count}쌍")
    return all_pairs


def convert_pair(img_path: Path, mask_path: Path, dst_img: Path, dst_lbl: Path) -> bool:
    mask_bgr = cv2.imread(str(mask_path))
    if mask_bgr is None:
        return False
    h, w = mask_bgr.shape[:2]
    lines = []
    for (b, g, r), class_id in COLOR_MAP.items():
        color_mask = cv2.inRange(mask_bgr, np.array([b, g, r]), np.array([b, g, r]))
        lines.extend(mask_to_yolo_segments(color_mask, class_id, h, w))
    if not lines:
        return False
    dst_lbl.write_text("\n".join(lines), encoding="utf-8")
    shutil.copy2(img_path, dst_img)
    return True


def main():
    print("VEPL 전체 데이터 변환 시작")
    print(f"대상 폴더: {VEPL_DIR}")

    print("\n[1/3] 파일 쌍 수집")
    all_pairs = collect_all_pairs()
    print(f"총 {len(all_pairs)}쌍 발견")

    print("\n[2/3] train/val 분할 (85:15)")
    random.seed(42)
    random.shuffle(all_pairs)
    n_train = int(len(all_pairs) * 0.85)
    splits = {"train": all_pairs[:n_train], "val": all_pairs[n_train:]}

    for split in splits:
        (OUTPUT_DIR / split / "images").mkdir(parents=True, exist_ok=True)
        (OUTPUT_DIR / split / "labels").mkdir(parents=True, exist_ok=True)

    print("\n[3/3] 변환 중...")
    converted = {"train": 0, "val": 0}
    skipped = 0

    for split, pairs in splits.items():
        for i, (img_path, mask_path, prefix) in enumerate(pairs):
            stem = f"vepl_{prefix}_{i:05d}"
            dst_img = OUTPUT_DIR / split / "images" / f"{stem}.png"
            dst_lbl = OUTPUT_DIR / split / "labels" / f"{stem}.txt"
            if convert_pair(img_path, mask_path, dst_img, dst_lbl):
                converted[split] += 1
            else:
                skipped += 1
        print(f"  {split}: {converted[split]}장 완료")

    (OUTPUT_DIR / "data.yaml").write_text(
        f"path: {OUTPUT_DIR.as_posix()}\n"
        f"train: train/images\nval: val/images\n"
        f"nc: {len(CLASS_NAMES)}\nnames: {CLASS_NAMES}\n",
        encoding="utf-8",
    )

    print(f"\n완료: train {converted['train']}장 / val {converted['val']}장 / 스킵 {skipped}장")
    print(f"출력: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
