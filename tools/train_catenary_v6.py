"""
catenary v6 — contact_wire 단일 클래스
- base: yolov8s-seg.pt (COCO pretrained, v1과 동일 베이스)
- dataset: catenary_wire (nc=1, contact_wire만)
- 중복 라벨 제거 완료
- epochs: 150, batch: 8
"""
import shutil
from pathlib import Path

ROOT      = Path(__file__).parent.parent
MODEL_OUT = ROOT / "backend" / "models"
DATA_YAML = ROOT / "datasets" / "catenary_wire" / "data.yaml"


def main():
    from ultralytics import YOLO

    print(f"base   : yolov8s-seg.pt (COCO pretrained)")
    print(f"dataset: {DATA_YAML}")
    print(f"train  : {len(list((DATA_YAML.parent / 'train' / 'images').glob('*')))}장")
    print(f"val    : {len(list((DATA_YAML.parent / 'val' / 'images').glob('*')))}장")
    print()

    model = YOLO("yolov8s-seg.pt")
    model.train(
        data=str(DATA_YAML),
        epochs=150,
        batch=8,
        imgsz=640,
        device="0",
        workers=0,
        half=True,
        cache="disk",
        project=str(MODEL_OUT / "runs"),
        name="catenary_v6",
        exist_ok=True,
        patience=30,
        close_mosaic=15,
        # 증강
        degrees=10.0,
        flipud=0.0,
        fliplr=0.5,
        hsv_h=0.02,
        hsv_s=0.5,
        hsv_v=0.5,
        mosaic=1.0,
        # 1클래스라 cls_loss 비중 낮춤
        cls=0.3,
        save=True,
        plots=True,
        verbose=True,
    )

    best = MODEL_OUT / "runs" / "catenary_v6" / "weights" / "best.pt"
    if best.exists():
        dst = MODEL_OUT / "catenary_v6.pt"
        shutil.copy2(best, dst)
        print(f"\n=== 완료: {dst} ===")
    else:
        print("\n[ERROR] best.pt 없음")


if __name__ == "__main__":
    main()
