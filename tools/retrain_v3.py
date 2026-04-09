"""
v3 모델 재학습 — 기존 v2 데이터 + 웹 수집 + 순회영상 병합

전차선 v3:
  catenary_v2 학습 데이터 (155장)
  + web_annotated 중 전차선 클래스 보유 이미지
  + patrol_annotated 전차선 클래스 보유 이미지

식생 v3:
  vegetation_v2 학습 데이터 (543장)
  + web_annotated 중 식생 클래스 보유 이미지
  + patrol_annotated 식생 클래스 보유 이미지

통합 클래스 순서 (auto_annotate_v3.py 기준):
  0:bracket  1:catenary_pole  2:clamp  3:contact_wire
  4:high_vegetation  5:insulator  6:low_vegetation
"""

import shutil
import random
from pathlib import Path

ROOT = Path(__file__).parent.parent

# 기존 v2 데이터
CAT_V2_DIR  = ROOT / "datasets" / "catenary_v2"
VEG_V2_DIR  = ROOT / "datasets" / "vegetation_v2"

# 새 어노테이션 데이터
WEB_DIR     = ROOT / "datasets" / "web_annotated"
PATROL_DIR  = ROOT / "datasets" / "patrol_annotated"

# v3 출력
CAT_V3_DIR  = ROOT / "datasets" / "catenary_v3"
VEG_V3_DIR  = ROOT / "datasets" / "vegetation_v3"
MODEL_OUT   = ROOT / "backend" / "models"

# 전차선 v3 클래스 (v2와 동일)
CAT_NAMES = ['bracket', 'catenary_pole', 'clamp', 'contact_wire', 'insulator']
# 식생 v3 클래스 (v2와 동일)
VEG_NAMES = ['low_vegetation', 'high_vegetation']

# 통합 어노테이션 클래스 ID 매핑
# auto_annotate_v3 기준: 0:bracket 1:catenary_pole 2:clamp 3:contact_wire 4:high_vegetation 5:insulator 6:low_vegetation
UNIFIED_TO_CAT = {0: 0, 1: 1, 2: 2, 3: 3, 5: 4}   # bracket=0, catenary_pole=1, clamp=2, contact_wire=3, insulator=4
UNIFIED_TO_VEG = {4: 1, 6: 0}                        # high_vegetation=1, low_vegetation=0


def remap_labels(src_label_dir, src_img_dir, dst_label_dir, dst_img_dir,
                  id_map: dict, prefix: str, require_any=True):
    """
    id_map: {unified_id → new_id}
    require_any: True면 해당 클래스가 하나라도 있는 이미지만 포함
    """
    dst_label_dir.mkdir(parents=True, exist_ok=True)
    dst_img_dir.mkdir(parents=True, exist_ok=True)
    count = 0

    for lbl_path in sorted(src_label_dir.glob("*.txt")):
        stem = lbl_path.stem
        img_path = None
        for ext in [".jpg", ".png", ".jpeg"]:
            p = src_img_dir / (stem + ext)
            if p.exists():
                img_path = p
                break
        if img_path is None:
            continue

        lines_in  = lbl_path.read_text(encoding="utf-8").strip().splitlines()
        lines_out = []
        for line in lines_in:
            parts = line.split()
            if not parts:
                continue
            old_id = int(parts[0])
            if old_id not in id_map:
                continue
            new_id = id_map[old_id]
            lines_out.append(f"{new_id} " + " ".join(parts[1:]))

        if require_any and not lines_out:
            continue  # 해당 클래스 없는 이미지 제외

        new_stem = f"{prefix}_{count:05d}"
        (dst_label_dir / f"{new_stem}.txt").write_text("\n".join(lines_out), encoding="utf-8")
        shutil.copy2(img_path, dst_img_dir / f"{new_stem}{img_path.suffix}")
        count += 1

    return count


def copy_v2_split(v2_dir, dst_label_dir, dst_img_dir, prefix):
    """기존 v2 train/val 이미지 복사 (라벨 그대로)."""
    dst_label_dir.mkdir(parents=True, exist_ok=True)
    dst_img_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for split in ["train", "val"]:
        lbl_dir = v2_dir / split / "labels"
        img_dir = v2_dir / split / "images"
        if not lbl_dir.exists():
            continue
        for lbl_path in sorted(lbl_dir.glob("*.txt")):
            stem = lbl_path.stem
            img_path = None
            for ext in [".jpg", ".png", ".jpeg"]:
                p = img_dir / (stem + ext)
                if p.exists():
                    img_path = p
                    break
            if img_path is None:
                continue
            new_stem = f"{prefix}_{count:05d}"
            shutil.copy2(lbl_path, dst_label_dir / f"{new_stem}.txt")
            shutil.copy2(img_path, dst_img_dir / f"{new_stem}{img_path.suffix}")
            count += 1
    return count


def split_train_val(img_dir, lbl_dir, out_dir, ratio=0.85, seed=42):
    imgs = sorted(img_dir.glob("*.*"))
    random.seed(seed)
    random.shuffle(imgs)
    n = int(len(imgs) * ratio)
    for split, subset in [("train", imgs[:n]), ("val", imgs[n:])]:
        (out_dir / split / "images").mkdir(parents=True, exist_ok=True)
        (out_dir / split / "labels").mkdir(parents=True, exist_ok=True)
        for img in subset:
            lbl = lbl_dir / (img.stem + ".txt")
            shutil.copy2(img, out_dir / split / "images" / img.name)
            if lbl.exists():
                shutil.copy2(lbl, out_dir / split / "labels" / (img.stem + ".txt"))
            else:
                (out_dir / split / "labels" / (img.stem + ".txt")).write_text("")


def write_yaml(out_dir, names):
    (out_dir / "data.yaml").write_text(
        f"path: {out_dir.as_posix()}\n"
        f"train: train/images\nval: val/images\n"
        f"nc: {len(names)}\nnames: {names}\n",
        encoding="utf-8",
    )


def build_catenary_v3():
    print("\n[1/2] 전차선 v3 데이터셋 병합")
    tmp = CAT_V3_DIR / "_tmp"

    # 기존 v2 데이터 (클래스 이미 전차선 형식)
    n1 = copy_v2_split(CAT_V2_DIR, tmp / "labels", tmp / "images", "cat_v2")
    print(f"  catenary_v2 기존: {n1}장")

    # web_annotated에서 전차선 클래스 추출
    n2 = 0
    if (WEB_DIR / "labels").exists():
        n2 = remap_labels(
            WEB_DIR / "labels", WEB_DIR / "images",
            tmp / "labels", tmp / "images",
            UNIFIED_TO_CAT, "cat_web"
        )
        print(f"  web_annotated (전차선): {n2}장")

    # patrol_annotated에서 전차선 클래스 추출
    n3 = 0
    if (PATROL_DIR / "labels").exists():
        n3 = remap_labels(
            PATROL_DIR / "labels", PATROL_DIR / "images",
            tmp / "labels", tmp / "images",
            UNIFIED_TO_CAT, "cat_patrol"
        )
        print(f"  patrol_annotated (전차선): {n3}장")

    total = n1 + n2 + n3
    print(f"  합계: {total}장")

    split_train_val(tmp / "images", tmp / "labels", CAT_V3_DIR)
    write_yaml(CAT_V3_DIR, CAT_NAMES)
    shutil.rmtree(tmp)
    print(f"  → {CAT_V3_DIR}")
    return total


def build_vegetation_v3():
    print("\n[2/2] 식생 v3 데이터셋 병합")
    tmp = VEG_V3_DIR / "_tmp"

    # 기존 v2 데이터
    n1 = copy_v2_split(VEG_V2_DIR, tmp / "labels", tmp / "images", "veg_v2")
    print(f"  vegetation_v2 기존: {n1}장")

    # web_annotated에서 식생 클래스 추출
    n2 = 0
    if (WEB_DIR / "labels").exists():
        n2 = remap_labels(
            WEB_DIR / "labels", WEB_DIR / "images",
            tmp / "labels", tmp / "images",
            UNIFIED_TO_VEG, "veg_web"
        )
        print(f"  web_annotated (식생): {n2}장")

    # patrol_annotated에서 식생 클래스 추출
    n3 = 0
    if (PATROL_DIR / "labels").exists():
        n3 = remap_labels(
            PATROL_DIR / "labels", PATROL_DIR / "images",
            tmp / "labels", tmp / "images",
            UNIFIED_TO_VEG, "veg_patrol"
        )
        print(f"  patrol_annotated (식생): {n3}장")

    total = n1 + n2 + n3
    print(f"  합계: {total}장")

    split_train_val(tmp / "images", tmp / "labels", VEG_V3_DIR)
    write_yaml(VEG_V3_DIR, VEG_NAMES)
    shutil.rmtree(tmp)
    print(f"  → {VEG_V3_DIR}")
    return total


def train_catenary_v3():
    from ultralytics import YOLO
    print("\n=== 전차선 v3 학습 ===")
    # v2 가중치에서 파인튜닝 (클래스 동일)
    base = MODEL_OUT / "catenary_v2.pt"
    model = YOLO(str(base) if base.exists() else "yolov8s-seg.pt")
    model.train(
        data=str(CAT_V3_DIR / "data.yaml"),
        epochs=100, batch=8, imgsz=640,
        project=str(MODEL_OUT / "runs"), name="catenary_v3",
        degrees=5.0, flipud=0.0, fliplr=0.5,
        mosaic=0.5, close_mosaic=20, patience=30,
        save=True, plots=True, verbose=True,
    )
    best = MODEL_OUT / "runs" / "catenary_v3" / "weights" / "best.pt"
    if best.exists():
        shutil.copy2(best, MODEL_OUT / "catenary_v3.pt")
        print(f"저장 → {MODEL_OUT / 'catenary_v3.pt'}")


def train_vegetation_v3():
    from ultralytics import YOLO
    print("\n=== 식생 v3 학습 ===")
    # v2 가중치에서 파인튜닝 (클래스 동일)
    base = MODEL_OUT / "vegetation_v2.pt"
    model = YOLO(str(base) if base.exists() else "yolov8s-seg.pt")
    model.train(
        data=str(VEG_V3_DIR / "data.yaml"),
        epochs=100, batch=8, imgsz=640,
        project=str(MODEL_OUT / "runs"), name="vegetation_v3",
        hsv_h=0.02, hsv_s=0.7, hsv_v=0.4,
        flipud=0.0, fliplr=0.5, mosaic=1.0,
        close_mosaic=20, patience=30,
        save=True, plots=True, verbose=True,
    )
    best = MODEL_OUT / "runs" / "vegetation_v3" / "weights" / "best.pt"
    if best.exists():
        shutil.copy2(best, MODEL_OUT / "vegetation_v3.pt")
        print(f"저장 → {MODEL_OUT / 'vegetation_v3.pt'}")


if __name__ == "__main__":
    import sys
    build_only = "--build-only" in sys.argv

    n_cat = build_catenary_v3()
    n_veg = build_vegetation_v3()

    print(f"\n데이터셋 구축 완료 - 전차선 {n_cat}장 / 식생 {n_veg}장")

    if not build_only:
        train_catenary_v3()
        train_vegetation_v3()
        print("\n=== v3 학습 전체 완료 ===")
    else:
        print("(--build-only 모드: 학습 건너뜀)")
