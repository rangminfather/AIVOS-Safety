"""
v4 모델 재학습 — v3 데이터 + VEPL 전량 + Open Images 병합 + 강화 증강

전차선 v4:
  catenary_v3 학습 데이터
  + openimages_catenary (Power line / Utility pole / Wire)

식생 v4:
  vegetation_v3 학습 데이터
  + vepl_yolo_full (VEPL 전량: WITHOUT + GEOMETRIC + SPECTRAL, ~7,980장)
  + openimages_vegetation (Tree / Plant / Bush)

강화 증강:
  - 야간 시뮬레이션 (hsv_v 낮춤)
  - 비/흐림 (blur augmentation)
  - 적극적 HSV/flip/mosaic
"""

import shutil
import random
from pathlib import Path

ROOT = Path(__file__).parent.parent

CAT_V3_DIR  = ROOT / "datasets" / "catenary_v3"
VEG_V3_DIR  = ROOT / "datasets" / "vegetation_v3"
VEPL_FULL   = ROOT / "datasets" / "vepl_yolo_full"
OI_CAT      = ROOT / "datasets" / "openimages_catenary"
OI_VEG      = ROOT / "datasets" / "openimages_vegetation"
CAT_V4_DIR  = ROOT / "datasets" / "catenary_v4"
VEG_V4_DIR  = ROOT / "datasets" / "vegetation_v4"
MODEL_OUT   = ROOT / "backend" / "models"

CAT_NAMES = ['bracket', 'catenary_pole', 'clamp', 'contact_wire', 'insulator']
VEG_NAMES = ['low_vegetation', 'high_vegetation']

# Open Images → vegetation 클래스 ID 재매핑 (저장 시 이미 변환됨, pass-through)
# VEPL full: vegetation=0, power_line=1 → 각 모델용 클래스 재매핑
# vegetation_v4: 0=low_vegetation, 1=high_vegetation
# VEPL vegetation(0) → low_vegetation(0), power_line(1)은 제외
VEPL_TO_VEG = {0: 0}   # vegetation → low_vegetation

# catenary_v4: 0=bracket, 1=catenary_pole, 2=clamp, 3=contact_wire, 4=insulator
# VEPL power_line(1) → contact_wire(3)
VEPL_TO_CAT = {1: 3}   # power_line → contact_wire


def copy_split(src_dir: Path, dst_img: Path, dst_lbl: Path, prefix: str, id_map: dict = None) -> int:
    """v3 train+val 이미지를 tmp에 복사. id_map: {old_id: new_id} 클래스 재매핑."""
    dst_img.mkdir(parents=True, exist_ok=True)
    dst_lbl.mkdir(parents=True, exist_ok=True)
    count = 0
    for split in ["train", "val"]:
        ldir = src_dir / split / "labels"
        idir = src_dir / split / "images"
        if not ldir.exists():
            continue
        for lbl in sorted(ldir.glob("*.txt")):
            img = None
            for ext in [".jpg", ".png", ".jpeg"]:
                p = idir / (lbl.stem + ext)
                if p.exists():
                    img = p
                    break
            if img is None:
                continue
            new_stem = f"{prefix}_{count:06d}"
            if id_map:
                lines_in = lbl.read_text(encoding="utf-8").strip().splitlines()
                lines_out = []
                for line in lines_in:
                    parts = line.split()
                    if not parts:
                        continue
                    old_id = int(parts[0])
                    if old_id not in id_map:
                        continue
                    lines_out.append(f"{id_map[old_id]} " + " ".join(parts[1:]))
                if not lines_out:
                    continue
                (dst_lbl / f"{new_stem}.txt").write_text("\n".join(lines_out), encoding="utf-8")
            else:
                shutil.copy2(lbl, dst_lbl / f"{new_stem}.txt")
            shutil.copy2(img, dst_img / f"{new_stem}{img.suffix}")
            count += 1
    return count


def copy_flat(src_dir: Path, dst_img: Path, dst_lbl: Path, prefix: str, id_map: dict = None) -> int:
    """images/ + labels/ 구조 (flat) 복사."""
    dst_img.mkdir(parents=True, exist_ok=True)
    dst_lbl.mkdir(parents=True, exist_ok=True)
    ldir = src_dir / "labels"
    idir = src_dir / "images"
    if not ldir.exists() or not idir.exists():
        return 0
    count = 0
    for lbl in sorted(ldir.glob("*.txt")):
        img = None
        for ext in [".jpg", ".png", ".jpeg"]:
            p = idir / (lbl.stem + ext)
            if p.exists():
                img = p
                break
        if img is None:
            continue
        if id_map:
            lines_in = lbl.read_text(encoding="utf-8").strip().splitlines()
            lines_out = []
            for line in lines_in:
                parts = line.split()
                if not parts:
                    continue
                old_id = int(parts[0])
                if old_id not in id_map:
                    continue
                lines_out.append(f"{id_map[old_id]} " + " ".join(parts[1:]))
            if not lines_out:
                continue
            new_stem = f"{prefix}_{count:06d}"
            (dst_lbl / f"{new_stem}.txt").write_text("\n".join(lines_out), encoding="utf-8")
        else:
            new_stem = f"{prefix}_{count:06d}"
            shutil.copy2(lbl, dst_lbl / f"{new_stem}.txt")
        new_stem = f"{prefix}_{count:06d}"
        shutil.copy2(img, dst_img / f"{new_stem}{img.suffix}")
        count += 1
    return count


def split_train_val(img_dir: Path, lbl_dir: Path, out_dir: Path, ratio=0.85, seed=42):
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


def write_yaml(out_dir: Path, names: list):
    (out_dir / "data.yaml").write_text(
        f"path: {out_dir.as_posix()}\n"
        f"train: train/images\nval: val/images\n"
        f"nc: {len(names)}\nnames: {names}\n",
        encoding="utf-8",
    )


def build_catenary_v4():
    print("\n[1/2] 전차선 v4 데이터셋 병합")
    tmp_img = CAT_V4_DIR / "_tmp" / "images"
    tmp_lbl = CAT_V4_DIR / "_tmp" / "labels"

    n1 = copy_split(CAT_V3_DIR, tmp_img, tmp_lbl, "cat_v3")
    print(f"  catenary_v3: {n1}장")

    # VEPL power_line → contact_wire
    n2 = 0
    if (VEPL_FULL / "train").exists():
        n2 = copy_split(VEPL_FULL, tmp_img, tmp_lbl, "vepl_wire", id_map=VEPL_TO_CAT)
        print(f"  vepl_yolo_full (power_line->contact_wire): {n2}장")

    n3 = 0
    if (OI_CAT / "images").exists():
        n3 = copy_flat(OI_CAT, tmp_img, tmp_lbl, "cat_oi")
        print(f"  openimages_catenary: {n3}장")

    total = n1 + n2 + n3
    print(f"  합계: {total}장")
    split_train_val(tmp_img, tmp_lbl, CAT_V4_DIR)
    write_yaml(CAT_V4_DIR, CAT_NAMES)
    shutil.rmtree(CAT_V4_DIR / "_tmp")
    print(f"  -> {CAT_V4_DIR}")
    return total


def build_vegetation_v4():
    print("\n[2/2] 식생 v4 데이터셋 병합")
    tmp_img = VEG_V4_DIR / "_tmp" / "images"
    tmp_lbl = VEG_V4_DIR / "_tmp" / "labels"

    n1 = copy_split(VEG_V3_DIR, tmp_img, tmp_lbl, "veg_v3")
    print(f"  vegetation_v3: {n1}장")

    # VEPL 전량 (vegetation 클래스만 추출, power_line 제외)
    n2 = 0
    if (VEPL_FULL / "train").exists():
        n2 = copy_split(VEPL_FULL, tmp_img, tmp_lbl, "vepl_full", id_map=VEPL_TO_VEG)
        print(f"  vepl_yolo_full (vegetation): {n2}장")

    n3 = 0
    if (OI_VEG / "images").exists():
        n3 = copy_flat(OI_VEG, tmp_img, tmp_lbl, "veg_oi")
        print(f"  openimages_vegetation: {n3}장")

    total = n1 + n2 + n3
    print(f"  합계: {total}장")
    split_train_val(tmp_img, tmp_lbl, VEG_V4_DIR)
    write_yaml(VEG_V4_DIR, VEG_NAMES)
    shutil.rmtree(VEG_V4_DIR / "_tmp")
    print(f"  -> {VEG_V4_DIR}")
    return total


def train_catenary_v4():
    from ultralytics import YOLO
    print("\n=== 전차선 v4 학습 ===")
    base = MODEL_OUT / "catenary_v3.pt"
    model = YOLO(str(base) if base.exists() else "yolov8s-seg.pt")
    model.train(
        data=str(CAT_V4_DIR / "data.yaml"),
        epochs=120, batch=8, imgsz=640,
        workers=2,
        project=str(MODEL_OUT / "runs"), name="catenary_v4",
        # 강화 증강
        degrees=10.0, flipud=0.0, fliplr=0.5,
        mosaic=1.0, close_mosaic=20, patience=40,
        hsv_h=0.02, hsv_s=0.5, hsv_v=0.5,
        save=True, plots=True, verbose=True,
    )
    best = MODEL_OUT / "runs" / "catenary_v4" / "weights" / "best.pt"
    if best.exists():
        shutil.copy2(best, MODEL_OUT / "catenary_v4.pt")
        print(f"저장 -> {MODEL_OUT / 'catenary_v4.pt'}")


def train_vegetation_v4():
    from ultralytics import YOLO
    print("\n=== 식생 v4 학습 ===")
    base = MODEL_OUT / "vegetation_v3.pt"
    model = YOLO(str(base) if base.exists() else "yolov8s-seg.pt")
    model.train(
        data=str(VEG_V4_DIR / "data.yaml"),
        epochs=120, batch=8, imgsz=640,
        workers=2,
        project=str(MODEL_OUT / "runs"), name="vegetation_v4",
        # 강화 증강 — 식생은 색상 다양성이 특히 중요
        hsv_h=0.05, hsv_s=0.9, hsv_v=0.6,
        flipud=0.0, fliplr=0.5, mosaic=1.0,
        close_mosaic=20, patience=40,
        save=True, plots=True, verbose=True,
    )
    best = MODEL_OUT / "runs" / "vegetation_v4" / "weights" / "best.pt"
    if best.exists():
        shutil.copy2(best, MODEL_OUT / "vegetation_v4.pt")
        print(f"저장 -> {MODEL_OUT / 'vegetation_v4.pt'}")


if __name__ == "__main__":
    import sys
    build_only = "--build-only" in sys.argv
    skip_cat   = "--veg-only" in sys.argv
    skip_veg   = "--cat-only" in sys.argv

    if not skip_cat:
        n_cat = build_catenary_v4()
    if not skip_veg:
        n_veg = build_vegetation_v4()

    print(f"\n데이터셋 구축 완료 - 전차선 {n_cat if not skip_cat else 'skip'}장 / 식생 {n_veg if not skip_veg else 'skip'}장")

    if not build_only:
        if not skip_cat:
            train_catenary_v4()
        if not skip_veg:
            train_vegetation_v4()
        print("\n=== v4 학습 전체 완료 ===")
    else:
        print("(--build-only 모드: 학습 건너뜀)")
