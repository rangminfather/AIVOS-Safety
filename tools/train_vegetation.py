"""
식생(Vegetation) 세그멘테이션 모델 학습 도구.
YOLOv8s-seg 기반, low/high 식생 분류.

전제 조건:
  - python tools/download_vepl.py 실행 완료
  - python tools/convert_vepl.py 실행 완료 → datasets/vepl_yolo/
  - (선택) 추가 도메인 데이터: datasets/vegetation_domain/ (YOLO-seg 포맷)

사용법:
    python tools/train_vegetation.py
    python tools/train_vegetation.py --finetune   # VEPL 학습 후 도메인 파인튜닝
    python tools/train_vegetation.py --epochs 120 --batch 16
"""

import argparse
import shutil
from pathlib import Path

VEPL_YAML = Path(__file__).parent.parent / "datasets" / "vepl_yolo" / "data.yaml"
DOMAIN_YAML = Path(__file__).parent.parent / "datasets" / "vegetation_domain" / "data.yaml"
MODEL_OUTPUT = Path(__file__).parent.parent / "backend" / "models"
BASE_MODEL = "yolov8s-seg.pt"


def train(data_yaml: Path, base_model: str, name: str, epochs: int, batch: int, imgsz: int):
    from ultralytics import YOLO
    MODEL_OUTPUT.mkdir(parents=True, exist_ok=True)
    project_dir = MODEL_OUTPUT / "runs"

    print(f"\n학습 시작: {name}")
    print(f"  모델: {base_model} | 데이터: {data_yaml}")
    print(f"  에폭: {epochs} | 배치: {batch} | 이미지 크기: {imgsz}")

    model = YOLO(base_model)
    model.train(
        data=str(data_yaml),
        epochs=epochs,
        batch=batch,
        imgsz=imgsz,
        project=str(project_dir),
        name=name,
        # 식생 특성 최적화: 색상 변화 증강 강화
        hsv_h=0.02,
        hsv_s=0.7,
        hsv_v=0.4,
        flipud=0.0,
        fliplr=0.5,
        scale=0.5,
        mosaic=1.0,
        close_mosaic=15,
        patience=30,
        save=True,
        plots=True,
        verbose=True,
    )

    best_pt = project_dir / name / "weights" / "best.pt"
    return best_pt


def main():
    parser = argparse.ArgumentParser(description="식생 세그멘테이션 모델 학습")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--finetune", action="store_true", help="VEPL 학습 후 도메인 데이터로 파인튜닝")
    args = parser.parse_args()

    try:
        from ultralytics import YOLO
    except ImportError:
        print("[ERROR] pip install ultralytics 실행 후 재시도")
        return

    if not VEPL_YAML.exists():
        print(f"[ERROR] VEPL 데이터 없음: {VEPL_YAML}")
        print("  먼저 실행:")
        print("    python tools/download_vepl.py")
        print("    python tools/convert_vepl.py")
        return

    # VEPL 데이터로 1차 학습
    best_pt = train(VEPL_YAML, BASE_MODEL, "vegetation_vepl", args.epochs, args.batch, args.imgsz)

    if args.finetune and DOMAIN_YAML.exists():
        # 도메인 데이터(.ts 추출본)로 파인튜닝
        print("\n도메인 파인튜닝 시작 (전차선 영상 식생 데이터)...")
        best_pt = train(DOMAIN_YAML, str(best_pt), "vegetation_domain_ft",
                        epochs=50, batch=args.batch, imgsz=args.imgsz)
    elif args.finetune:
        print(f"\n[SKIP] 도메인 데이터 없음: {DOMAIN_YAML}")
        print("  .ts 영상에서 식생 프레임을 라벨링 후 datasets/vegetation_domain/ 에 배치하면 파인튜닝 가능")

    if best_pt and best_pt.exists():
        dest = MODEL_OUTPUT / "vegetation_v1.pt"
        shutil.copy2(best_pt, dest)
        print(f"\n학습 완료 → {dest}")
    else:
        print("\n[WARN] best.pt 생성 실패, 학습 로그 확인 필요")


if __name__ == "__main__":
    main()
