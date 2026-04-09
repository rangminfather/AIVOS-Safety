"""
모델 추론 결과 시각적 검수 도구

사용법:
    python tools/review_detections.py --model catenary   # 전차선 v3
    python tools/review_detections.py --model vegetation # 식생 v3
    python tools/review_detections.py --model both       # 둘 다

키보드:
    o  → 정상 (다음 이미지)
    x  → 오탐 (없는데 잡음)
    m  → 미탐 마킹 (→ 별도 폴더 저장)
    s  → 건너뜀
    q  → 종료

결과: review_results/ 폴더에 오탐/미탐 이미지 분류 저장
"""

import argparse
import shutil
from pathlib import Path

import cv2
import numpy as np

ROOT       = Path(__file__).parent.parent
MODEL_DIR  = ROOT / "backend" / "models"
RESULT_DIR = ROOT / "review_results"

# 검수할 이미지 소스 (순서대로 시도)
IMAGE_SOURCES = [
    ROOT / "datasets" / "rail_patrol_frames",
    ROOT / "datasets" / "web_annotated" / "images",
    ROOT / "datasets" / "patrol_annotated" / "images",
    ROOT / "datasets" / "frames",
]

CLASS_COLORS = {
    "catenary_pole":  (56, 182, 255),
    "bracket":        (46, 204, 113),
    "insulator":      (155, 89, 182),
    "clamp":          (241, 196, 15),
    "contact_wire":   (0,  200, 255),
    "low_vegetation": (0,  200, 80),
    "high_vegetation":(0,  120, 40),
}


def collect_images(limit=200) -> list[Path]:
    imgs = []
    for src in IMAGE_SOURCES:
        if src.exists():
            for ext in ["*.jpg", "*.jpeg", "*.png"]:
                imgs.extend(src.rglob(ext))
    # 중복 제거, 랜덤 샘플
    imgs = list(set(imgs))
    import random
    random.seed(42)
    random.shuffle(imgs)
    return imgs[:limit]


def load_models(mode: str):
    from ultralytics import YOLO
    models = {}

    if mode in ("catenary", "both"):
        for v in ["v3", "v2", "v1"]:
            p = MODEL_DIR / f"catenary_{v}.pt"
            if p.exists():
                models["catenary"] = YOLO(str(p))
                print(f"전차선 모델: catenary_{v}.pt")
                break

    if mode in ("vegetation", "both"):
        for v in ["v3", "v2", "v1"]:
            p = MODEL_DIR / f"vegetation_{v}.pt"
            if p.exists():
                models["vegetation"] = YOLO(str(p))
                print(f"식생 모델: vegetation_{v}.pt")
                break

    return models


def run_inference(frame, models, conf=0.30):
    h, w = frame.shape[:2]
    overlay = frame.copy()
    out = frame.copy()
    detections = []

    for model_name, model in models.items():
        results = model(frame, conf=conf, verbose=False)
        for result in results:
            boxes = result.boxes
            masks = result.masks
            for i, box in enumerate(boxes):
                cls_id     = int(box.cls[0])
                class_name = model.names.get(cls_id, f"cls_{cls_id}")
                confidence = float(box.conf[0])
                x1, y1 = int(box.xyxy[0][0]), int(box.xyxy[0][1])
                x2, y2 = int(box.xyxy[0][2]), int(box.xyxy[0][3])

                color = CLASS_COLORS.get(class_name, (200, 200, 200))

                if masks is not None and i < len(masks.data):
                    raw_mask = masks.data[i].cpu().numpy()
                    resized  = cv2.resize(raw_mask, (w, h), interpolation=cv2.INTER_NEAREST)
                    binary   = (resized > 0.5)
                    overlay[binary] = color

                cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
                label = f"{class_name} {confidence:.2f}"
                (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
                cv2.rectangle(out, (x1, y1 - th - 6), (x1 + tw + 4, y1), color, -1)
                cv2.putText(out, label, (x1 + 2, y1 - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
                detections.append(class_name)

    cv2.addWeighted(overlay, 0.35, out, 0.65, 0, out)
    return out, detections


def draw_hud(frame, img_path, idx, total, detections, mode):
    h, w = frame.shape[:2]
    info = f"[{idx+1}/{total}] {img_path.name}"
    det_str = ", ".join(detections) if detections else "탐지 없음"

    cv2.rectangle(frame, (0, 0), (w, 60), (0, 0, 0), -1)
    cv2.putText(frame, info,    (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)
    cv2.putText(frame, det_str, (8, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.5,  (0, 220, 100),  1)

    cv2.rectangle(frame, (0, h - 30), (w, h), (0, 0, 0), -1)
    guide = "o:정상  x:오탐  m:미탐  s:건너뜀  q:종료"
    cv2.putText(frame, guide, (8, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1)
    return frame


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["catenary", "vegetation", "both"], default="both")
    parser.add_argument("--conf",  type=float, default=0.30)
    parser.add_argument("--limit", type=int,   default=200, help="최대 검수 이미지 수")
    args = parser.parse_args()

    # 결과 폴더
    fp_dir = RESULT_DIR / "false_positive"   # 오탐
    fn_dir = RESULT_DIR / "false_negative"   # 미탐
    ok_dir = RESULT_DIR / "ok"
    for d in [fp_dir, fn_dir, ok_dir]:
        d.mkdir(parents=True, exist_ok=True)

    print(f"모델 로딩 중...")
    models = load_models(args.model)
    if not models:
        print("[ERROR] 모델 파일 없음 — 먼저 학습을 완료하세요.")
        return

    images = collect_images(args.limit)
    print(f"검수 대상: {len(images)}장")
    print("창이 열리면 키보드로 분류하세요. (o/x/m/s/q)")

    stats = {"ok": 0, "fp": 0, "fn": 0, "skip": 0}
    cv2.namedWindow("검수", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("검수", 1280, 720)

    for idx, img_path in enumerate(images):
        raw = cv2.imdecode(
            np.frombuffer(img_path.read_bytes(), np.uint8), cv2.IMREAD_COLOR
        )
        if raw is None:
            continue

        result_frame, detections = run_inference(raw, models, args.conf)
        display = draw_hud(result_frame, img_path, idx, len(images), detections, args.model)

        cv2.imshow("검수", display)

        while True:
            key = cv2.waitKey(0) & 0xFF
            stem = f"{idx:05d}_{img_path.stem}"

            if key == ord('o'):   # 정상
                shutil.copy2(img_path, ok_dir / f"{stem}.jpg")
                stats["ok"] += 1
                break
            elif key == ord('x'): # 오탐
                cv2.imwrite(str(fp_dir / f"{stem}.jpg"), result_frame)
                stats["fp"] += 1
                break
            elif key == ord('m'): # 미탐
                cv2.imwrite(str(fn_dir / f"{stem}.jpg"), raw)  # 원본 저장
                stats["fn"] += 1
                break
            elif key == ord('s'): # 건너뜀
                stats["skip"] += 1
                break
            elif key == ord('q'): # 종료
                cv2.destroyAllWindows()
                print(f"\n=== 검수 결과 ===")
                print(f"  정상:   {stats['ok']}장")
                print(f"  오탐:   {stats['fp']}장")
                print(f"  미탐:   {stats['fn']}장")
                print(f"  건너뜀: {stats['skip']}장")
                print(f"결과 저장: {RESULT_DIR}")
                return

    cv2.destroyAllWindows()
    print(f"\n=== 검수 완료 ===")
    print(f"  정상:   {stats['ok']}장")
    print(f"  오탐:   {stats['fp']}장  → {fp_dir}")
    print(f"  미탐:   {stats['fn']}장  → {fn_dir}")
    print(f"  건너뜀: {stats['skip']}장")
    total_judged = stats['ok'] + stats['fp'] + stats['fn']
    if total_judged > 0:
        accuracy = stats['ok'] / total_judged * 100
        print(f"\n체감 정확도: {accuracy:.1f}%")


if __name__ == "__main__":
    main()
