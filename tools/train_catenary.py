"""
전차선(Catenary) 탐지 모델 학습 도구.
YOLOv8s-seg 기반, 전차선 부품 instance segmentation.

전제 조건:
  - Roboflow 등에서 어노테이션 완료 후 YOLO-seg 포맷으로 내보낸 데이터셋
  - datasets/catenary_annotated/ 폴더에 data.yaml 포함

사용법:
    python tools/train_catenary.py
    python tools/train_catenary.py --epochs 150 --batch 16
    python tools/train_catenary.py --resume   # 이전 학습 이어서

클래스:
    0: catenary_pole   (전주/지지주)
    1: bracket         (브래킷/암)
    2: insulator       (애자)
    3: clamp           (클램프)
    4: contact_wire    (접촉선/가선)
"""

import argparse
from pathlib import Path

DATASET_DIR = Path(__file__).parent.parent / "datasets" / "catenary_annotated"
MODEL_OUTPUT = Path(__file__).parent.parent / "backend" / "models"
BASE_MODEL = "yolov8s-seg.pt"


def main():
    parser = argparse.ArgumentParser(description="전차선 탐지 모델 학습")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--resume", action="store_true", help="이전 학습 이어서")
    parser.add_argument("--name", type=str, default="catenary_v1")
    args = parser.parse_args()

    data_yaml = DATASET_DIR / "data.yaml"
    if not data_yaml.exists():
        print(f"[ERROR] 데이터셋 없음: {data_yaml}")
        print("\n준비 방법:")
        print("  1. python tools/extract_frames.py 로 .ts 영상에서 프레임 추출")
        print("  2. Roboflow(https://roboflow.com)에 업로드")
        print("  3. 전차선 부품 라벨링 (catenary_pole / bracket / insulator / clamp / contact_wire)")
        print("  4. YOLO-seg 포맷으로 내보내기 → datasets/catenary_annotated/")
        return

    try:
        from ultralytics import YOLO
    except ImportError:
        print("[ERROR] ultralytics 미설치. pip install ultralytics 실행 후 재시도")
        return

    MODEL_OUTPUT.mkdir(parents=True, exist_ok=True)
    project_dir = MODEL_OUTPUT / "runs"

    print(f"모델: {BASE_MODEL}")
    print(f"데이터: {data_yaml}")
    print(f"에폭: {args.epochs} | 배치: {args.batch} | 이미지 크기: {args.imgsz}")

    model = YOLO(BASE_MODEL)
    results = model.train(
        data=str(data_yaml),
        epochs=args.epochs,
        batch=args.batch,
        imgsz=args.imgsz,
        project=str(project_dir),
        name=args.name,
        resume=args.resume,
        # 전차선 특성 최적화
        degrees=5.0,       # 카메라 기울어짐 대응 소폭 회전 증강
        flipud=0.0,        # 상하 반전 없음 (현실에 없음)
        fliplr=0.5,        # 좌우 반전
        mosaic=0.5,        # 모자이크 증강 (데이터 적을 때 유효)
        close_mosaic=20,   # 마지막 20 에폭은 모자이크 끔
        patience=30,       # early stopping
        save=True,
        plots=True,
        verbose=True,
    )

    # best.pt를 backend/models/에 복사
    best_pt = project_dir / args.name / "weights" / "best.pt"
    if best_pt.exists():
        dest = MODEL_OUTPUT / "catenary_v1.pt"
        import shutil
        shutil.copy2(best_pt, dest)
        print(f"\n학습 완료 → {dest}")
        print("다음 단계: backend에서 CatenaryDetector 가 이 모델을 자동으로 로드합니다")
    else:
        print(f"\n[WARN] best.pt 없음, 수동으로 {project_dir / args.name} 확인 필요")


if __name__ == "__main__":
    main()
