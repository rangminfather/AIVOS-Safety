"""
Open Images v7에서 전차선/식생 관련 클래스 다운로드
fiftyone 사용: pip install fiftyone

다운로드 클래스:
  전차선용: "Power line", "Utility pole", "Wire"
  식생용:   "Tree", "Plant", "Flower", "Houseplant" → 철도 맥락만 필터는 어려우므로 전체

출력:
  datasets/openimages_catenary/  (images/ + labels/)
  datasets/openimages_vegetation/ (images/ + labels/)
"""

import os
import shutil
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).parent.parent
OUT_CAT = ROOT / "datasets" / "openimages_catenary"
OUT_VEG = ROOT / "datasets" / "openimages_vegetation"

# 전차선 관련 클래스 → catenary 매핑
CAT_CLASS_MAP = {
    "Power line": "contact_wire",
    "Wire": "contact_wire",
    "Utility pole": "catenary_pole",
}

# 식생 관련 클래스 → vegetation 매핑
VEG_CLASS_MAP = {
    "Tree": "high_vegetation",
    "Plant": "low_vegetation",
    "Flower": "low_vegetation",
    "Houseplant": "low_vegetation",
    "Bush": "low_vegetation",
}

# 통합 클래스 (retrain_v3 기준)
CAT_NAMES = ['bracket', 'catenary_pole', 'clamp', 'contact_wire', 'insulator']
VEG_NAMES = ['low_vegetation', 'high_vegetation']
CAT_TO_ID = {v: i for i, v in enumerate(CAT_NAMES)}
VEG_TO_ID = {v: i for i, v in enumerate(VEG_NAMES)}


def detections_to_yolo(detections, class_map, yolo_id_map, img_w, img_h, out_lbl: Path):
    """fiftyone Detection → YOLO bbox 변환 (seg 없을 시 bbox fallback)."""
    lines = []
    for det in detections.detections:
        label = det.label
        if label not in class_map:
            continue
        yolo_class = class_map[label]
        yolo_id = yolo_id_map.get(yolo_class)
        if yolo_id is None:
            continue
        # fiftyone bbox: [top-left-x, top-left-y, width, height] in [0,1]
        x, y, w, h = det.bounding_box
        cx, cy = x + w / 2, y + h / 2
        lines.append(f"{yolo_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
    if lines:
        out_lbl.write_text("\n".join(lines), encoding="utf-8")
        return True
    return False


def download_and_convert(
    classes: list[str],
    class_map: dict,
    yolo_id_map: dict,
    out_dir: Path,
    max_samples: int = 500,
    split: str = "validation",
):
    try:
        import fiftyone as fo
        import fiftyone.zoo as foz
    except ImportError:
        print("[ERROR] fiftyone 미설치: pip install fiftyone")
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "images").mkdir(exist_ok=True)
    (out_dir / "labels").mkdir(exist_ok=True)

    print(f"\n  클래스: {classes} / 최대 {max_samples}장")
    dataset = foz.load_zoo_dataset(
        "open-images-v7",
        split=split,
        label_types=["detections"],
        classes=classes,
        max_samples=max_samples,
        seed=42,
        shuffle=True,
        dataset_name=f"oi_{out_dir.name}_{split}",
        overwrite=True,
    )

    saved = 0
    for sample in dataset:
        if sample.ground_truth is None:
            continue
        src = Path(sample.filepath)
        if not src.exists():
            continue

        img = cv2.imread(str(src))
        if img is None:
            continue
        h, w = img.shape[:2]

        stem = f"oi_{saved:05d}"
        dst_img = out_dir / "images" / f"{stem}.jpg"
        dst_lbl = out_dir / "labels" / f"{stem}.txt"

        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok:
            continue
        dst_img.write_bytes(buf.tobytes())

        if detections_to_yolo(sample.ground_truth, class_map, yolo_id_map, w, h, dst_lbl):
            saved += 1
        else:
            dst_img.unlink(missing_ok=True)

    print(f"  저장: {saved}장 → {out_dir}")
    return saved


def main():
    print("[1/2] Open Images - 전차선 관련 클래스 다운로드")
    n_cat = download_and_convert(
        classes=list(CAT_CLASS_MAP.keys()),
        class_map=CAT_CLASS_MAP,
        yolo_id_map=CAT_TO_ID,
        out_dir=OUT_CAT,
        max_samples=600,
    )

    print("[2/2] Open Images - 식생 관련 클래스 다운로드")
    n_veg = download_and_convert(
        classes=list(VEG_CLASS_MAP.keys()),
        class_map=VEG_CLASS_MAP,
        yolo_id_map=VEG_TO_ID,
        out_dir=OUT_VEG,
        max_samples=800,
    )

    print(f"\n완료: 전차선 {n_cat}장 / 식생 {n_veg}장")
    print("다음 단계: python tools/retrain_v4.py")


if __name__ == "__main__":
    main()
