"""
catenary v5 학습
- base: catenary_v4.pt (v4 도메인 지식 유지)
- dataset: catenary_v4 (중복 라벨 정리 완료)
- epochs: 80 (v4가 이미 수렴했으니 절반+)
"""

import sys
import shutil
from pathlib import Path

ROOT       = Path(__file__).parent.parent
MODEL_OUT  = ROOT / "backend" / "models"
CAT_V4_DIR = ROOT / "datasets" / "catenary_v4"
LAST_PT    = MODEL_OUT / "runs" / "catenary_v5" / "weights" / "last.pt"


def main():
    from ultralytics import YOLO

    resume = "--resume" in sys.argv

    if resume:
        if not LAST_PT.exists():
            print(f"[ERROR] no checkpoint: {LAST_PT}")
            return
        print(f"[RESUME] {LAST_PT}")
        model = YOLO(str(LAST_PT))
        model.train(resume=True)
    else:
        base = MODEL_OUT / "catenary_v4.pt"
        if not base.exists():
            print(f"[ERROR] {base} not found")
            return

        print(f"base model : {base}")
        print(f"dataset    : {CAT_V4_DIR / 'data.yaml'}")
        print(f"train imgs : {len(list((CAT_V4_DIR / 'train' / 'images').glob('*')))}")
        print(f"val   imgs : {len(list((CAT_V4_DIR / 'val' / 'images').glob('*')))}")
        print()

        model = YOLO(str(base))
        model.train(
            data=str(CAT_V4_DIR / "data.yaml"),
            epochs=80,
            batch=4,
            imgsz=640,
            device="0",
            workers=0,
            half=True,
            cache="disk",
            project=str(MODEL_OUT / "runs"),
            name="catenary_v5",
            exist_ok=True,
            patience=30,
            close_mosaic=15,
            degrees=10.0,
            flipud=0.0,
            fliplr=0.5,
            mosaic=1.0,
            hsv_h=0.02,
            hsv_s=0.5,
            hsv_v=0.5,
            save=True,
            plots=True,
            verbose=True,
        )

    best = MODEL_OUT / "runs" / "catenary_v5" / "weights" / "best.pt"
    if best.exists():
        dst = MODEL_OUT / "catenary_v5.pt"
        shutil.copy2(best, dst)
        print(f"\n=== done: {dst} ===")
    else:
        print("\n[ERROR] best.pt not found")


if __name__ == "__main__":
    main()
