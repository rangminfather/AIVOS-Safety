"""
v2 모델 재학습 — 기존 데이터 + 사고현장 데이터 병합 후 학습.

전차선 v2: catenary_annotated(64장) + contact_annotated 전차선 클래스(91장)
식생    v2: vepl_yolo(452장) + contact_annotated 식생 클래스(91장) 파인튜닝
"""

import shutil
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent

# 소스 데이터셋
CATENARY_DIR = ROOT / "datasets" / "catenary_annotated"
CONTACT_DIR  = ROOT / "datasets" / "contact_annotated"
VEPL_DIR     = ROOT / "datasets" / "vepl_yolo"

# v2 병합 출력 폴더
CAT_V2_DIR   = ROOT / "datasets" / "catenary_v2"
VEG_V2_DIR   = ROOT / "datasets" / "vegetation_v2"

MODEL_OUT    = ROOT / "backend" / "models"

# ── 전차선 v2 클래스 정의 ─────────────────────────────────────────────────────
# catenary_annotated 클래스: ['bracket','catenary_pole','clamp','contact_wire','insulator']
CAT_OLD_NAMES  = ['bracket', 'catenary_pole', 'clamp', 'contact_wire', 'insulator']
# contact_annotated 클래스: ['catenary_pole','contact_wire','high_vegetation','low_vegetation']
CON_NAMES      = ['catenary_pole', 'contact_wire', 'high_vegetation', 'low_vegetation']

# v2 통합 클래스 (전차선 관련만)
CAT_V2_NAMES   = ['bracket', 'catenary_pole', 'clamp', 'contact_wire', 'insulator']

# ── 식생 v2 클래스 정의 ───────────────────────────────────────────────────────
# vepl_yolo 클래스: ['vegetation','power_line']  → vegetation=0 만 사용
# contact_annotated: high_vegetation=2, low_vegetation=3
VEG_V2_NAMES   = ['low_vegetation', 'high_vegetation']


def copy_labels_remapped(src_label_dir, src_img_dir, dst_label_dir, dst_img_dir,
                          src_names, dst_names, prefix, filter_classes=None):
    """
    라벨을 클래스 ID 재매핑해서 복사.
    filter_classes: src_names 중 포함할 클래스명 리스트 (None=전부)
    """
    dst_label_dir.mkdir(parents=True, exist_ok=True)
    dst_img_dir.mkdir(parents=True, exist_ok=True)

    count = 0
    for lbl_path in sorted(src_label_dir.glob("*.txt")):
        stem = lbl_path.stem
        # 이미지 찾기
        img_path = None
        for ext in ['.jpg', '.png', '.jpeg']:
            p = src_img_dir / (stem + ext)
            if p.exists():
                img_path = p
                break
        if img_path is None:
            continue

        lines_in  = lbl_path.read_text(encoding='utf-8').strip().splitlines()
        lines_out = []
        for line in lines_in:
            parts = line.split()
            if not parts:
                continue
            old_id   = int(parts[0])
            old_name = src_names[old_id] if old_id < len(src_names) else None
            if old_name is None:
                continue
            if filter_classes and old_name not in filter_classes:
                continue
            if old_name not in dst_names:
                continue
            new_id = dst_names.index(old_name)
            lines_out.append(f"{new_id} " + " ".join(parts[1:]))

        # 유효 라벨 없어도 이미지는 포함 (배경 학습)
        new_stem  = f"{prefix}_{count:05d}"
        (dst_label_dir / f"{new_stem}.txt").write_text(
            "\n".join(lines_out), encoding='utf-8')
        shutil.copy2(img_path, dst_img_dir / f"{new_stem}{img_path.suffix}")
        count += 1

    return count


def write_yaml(out_dir, names):
    (out_dir / "data.yaml").write_text(
        f"path: {out_dir.as_posix()}\n"
        f"train: train/images\nval: val/images\n"
        f"nc: {len(names)}\nnames: {names}\n",
        encoding='utf-8'
    )


def split_train_val(img_dir, lbl_dir, out_dir, ratio=0.85, seed=42):
    import random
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


def build_catenary_v2():
    print("\n[1/2] 전차선 v2 데이터셋 병합")
    tmp = CAT_V2_DIR / "_tmp"

    # catenary_annotated 전체 복사
    n1 = copy_labels_remapped(
        CATENARY_DIR / "labels", CATENARY_DIR / "images",
        tmp / "labels", tmp / "images",
        CAT_OLD_NAMES, CAT_V2_NAMES, "cat", filter_classes=None
    )
    print(f"  catenary_annotated: {n1}장")

    # contact_annotated 중 전차선 클래스만
    n2 = copy_labels_remapped(
        CONTACT_DIR / "labels", CONTACT_DIR / "images",
        tmp / "labels", tmp / "images",
        CON_NAMES, CAT_V2_NAMES, "con",
        filter_classes=['catenary_pole', 'contact_wire']
    )
    print(f"  contact_annotated (전차선): {n2}장")
    print(f"  합계: {n1+n2}장")

    split_train_val(tmp / "images", tmp / "labels", CAT_V2_DIR)
    write_yaml(CAT_V2_DIR, CAT_V2_NAMES)
    shutil.rmtree(tmp)
    print(f"  → {CAT_V2_DIR}")


def build_vegetation_v2():
    print("\n[2/2] 식생 v2 데이터셋 병합")
    tmp = VEG_V2_DIR / "_tmp"

    # vepl_yolo: vegetation(0) → low_vegetation(0) 으로 매핑 (power_line 제외)
    n1 = copy_labels_remapped(
        VEPL_DIR / "train" / "labels", VEPL_DIR / "train" / "images",
        tmp / "labels", tmp / "images",
        ['vegetation', 'power_line'], VEG_V2_NAMES, "vepl",
        filter_classes=['vegetation']
    )
    # vepl val도 포함
    n1v = copy_labels_remapped(
        VEPL_DIR / "val" / "labels", VEPL_DIR / "val" / "images",
        tmp / "labels", tmp / "images",
        ['vegetation', 'power_line'], VEG_V2_NAMES, "vepl_v",
        filter_classes=['vegetation']
    )
    print(f"  VEPL: {n1+n1v}장 (vegetation → low_vegetation)")

    # contact_annotated: high/low vegetation
    n2 = copy_labels_remapped(
        CONTACT_DIR / "labels", CONTACT_DIR / "images",
        tmp / "labels", tmp / "images",
        CON_NAMES, VEG_V2_NAMES, "con",
        filter_classes=['high_vegetation', 'low_vegetation']
    )
    print(f"  contact_annotated (식생): {n2}장")
    print(f"  합계: {n1+n1v+n2}장")

    split_train_val(tmp / "images", tmp / "labels", VEG_V2_DIR)
    write_yaml(VEG_V2_DIR, VEG_V2_NAMES)
    shutil.rmtree(tmp)
    print(f"  → {VEG_V2_DIR}")


def train_catenary_v2():
    from ultralytics import YOLO
    print("\n=== 전차선 v2 학습 시작 ===")
    model = YOLO("yolov8s-seg.pt")
    model.train(
        data=str(CAT_V2_DIR / "data.yaml"),
        epochs=120, batch=8, imgsz=640,
        project=str(MODEL_OUT / "runs"), name="catenary_v2",
        degrees=5.0, flipud=0.0, fliplr=0.5,
        mosaic=0.5, close_mosaic=20, patience=35,
        save=True, plots=True, verbose=True,
    )
    best = MODEL_OUT / "runs" / "catenary_v2" / "weights" / "best.pt"
    if best.exists():
        shutil.copy2(best, MODEL_OUT / "catenary_v2.pt")
        print(f"저장 → {MODEL_OUT / 'catenary_v2.pt'}")


def train_vegetation_v2():
    from ultralytics import YOLO
    print("\n=== 식생 v2 학습 시작 (v1 파인튜닝) ===")
    # v1 가중치에서 파인튜닝
    base = MODEL_OUT / "vegetation_v1.pt"
    model = YOLO(str(base) if base.exists() else "yolov8s-seg.pt")
    model.train(
        data=str(VEG_V2_DIR / "data.yaml"),
        epochs=80, batch=8, imgsz=640,
        project=str(MODEL_OUT / "runs"), name="vegetation_v2",
        hsv_h=0.02, hsv_s=0.7, hsv_v=0.4,
        flipud=0.0, fliplr=0.5, mosaic=1.0,
        close_mosaic=15, patience=30,
        save=True, plots=True, verbose=True,
    )
    best = MODEL_OUT / "runs" / "vegetation_v2" / "weights" / "best.pt"
    if best.exists():
        shutil.copy2(best, MODEL_OUT / "vegetation_v2.pt")
        print(f"저장 → {MODEL_OUT / 'vegetation_v2.pt'}")


if __name__ == "__main__":
    build_catenary_v2()
    build_vegetation_v2()
    train_catenary_v2()
    train_vegetation_v2()
    print("\n=== v2 학습 전체 완료 ===")
