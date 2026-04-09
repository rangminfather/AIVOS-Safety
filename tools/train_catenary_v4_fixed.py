"""
catenary v4 학습 - 안정화 설정
- base: catenary_v3.pt (도메인 지식 유지)
- batch=4 (v8x-seg 16GB VRAM 메모리 단편화 방지)
- half=True (FP16, VRAM 절감)
- cache='disk' (에폭마다 1.3GB 재읽기 방지)
- workers=0 (Windows DataLoader 안전)
- device='0' (GPU 명시)

사용법:
  처음 시작:  python tools/train_catenary_v4_fixed.py
  이어서 재개: python tools/train_catenary_v4_fixed.py --resume
"""

import sys
import shutil
from pathlib import Path

ROOT       = Path(__file__).parent.parent
MODEL_OUT  = ROOT / "backend" / "models"
CAT_V4_DIR = ROOT / "datasets" / "catenary_v4"
LAST_PT    = MODEL_OUT / "runs" / "catenary_v4_fixed" / "weights" / "last.pt"


def main():
    from ultralytics import YOLO

    resume = "--resume" in sys.argv

    if resume:
        if not LAST_PT.exists():
            print(f"[ERROR] 재개할 체크포인트 없음: {LAST_PT}")
            return
        print(f"[RESUME] {LAST_PT} 에서 이어서 학습")
        model = YOLO(str(LAST_PT))
        model.train(resume=True)
    else:
        base = MODEL_OUT / "catenary_v3.pt"
        if not base.exists():
            print(f"[ERROR] {base} 없음")
            return

        print(f"base model : {base}")
        print(f"dataset    : {CAT_V4_DIR / 'data.yaml'}")
        print(f"train imgs : {len(list((CAT_V4_DIR / 'train' / 'images').glob('*')))}")
        print(f"val   imgs : {len(list((CAT_V4_DIR / 'val' / 'images').glob('*')))}")
        print()

        model = YOLO(str(base))
        model.train(
            data=str(CAT_V4_DIR / "data.yaml"),
            epochs=120,
            batch=4,
            imgsz=640,
            device="0",
            workers=0,
            half=True,
            cache="disk",
            project=str(MODEL_OUT / "runs"),
            name="catenary_v4_fixed",
            exist_ok=True,
            patience=40,
            close_mosaic=20,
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

    best = MODEL_OUT / "runs" / "catenary_v4_fixed" / "weights" / "best.pt"
    if best.exists():
        dst = MODEL_OUT / "catenary_v4.pt"
        shutil.copy2(best, dst)
        print(f"\n=== 완료: {dst} ===")
    else:
        print("\n[ERROR] best.pt 없음")


if __name__ == "__main__":
    main()
