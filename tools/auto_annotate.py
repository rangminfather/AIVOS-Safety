"""
자동 사전 어노테이션 도구 — GroundedSAM 기반

텍스트 프롬프트로 89장을 자동 라벨링 → YOLO-seg 포맷 저장.
사용자는 Roboflow에서 검수(수정/확인)만 하면 됩니다.

사용법:
    python tools/auto_annotate.py
    python tools/auto_annotate.py --conf 0.25   # 신뢰도 낮춰서 더 많이 잡기
"""

import argparse
import shutil
from pathlib import Path

FRAMES_DIR = Path(__file__).parent.parent / "datasets" / "frames"
OUTPUT_DIR = Path(__file__).parent.parent / "datasets" / "catenary_annotated"

# 텍스트 프롬프트 → 클래스명 매핑
# 여러 프롬프트를 같은 클래스에 매핑 가능 (더 잘 잡힘)
CATENARY_ONTOLOGY = {
    "electric pole":              "catenary_pole",
    "utility pole":               "catenary_pole",
    "steel pole":                 "catenary_pole",
    "catenary support pole":      "catenary_pole",
    "bracket arm":                "bracket",
    "cantilever bracket":         "bracket",
    "overhead wire support":      "bracket",
    "insulator":                  "insulator",
    "suspension insulator":       "insulator",
    "overhead contact wire":      "contact_wire",
    "catenary wire":              "contact_wire",
    "electric wire":              "contact_wire",
    "clamp":                      "clamp",
    "wire clamp":                 "clamp",
}

VEGETATION_ONTOLOGY = {
    "tree":                       "high_vegetation",
    "tall tree":                  "high_vegetation",
    "bush":                       "low_vegetation",
    "shrub":                      "low_vegetation",
    "grass":                      "low_vegetation",
    "weed":                       "low_vegetation",
    "vegetation":                 "low_vegetation",
}


def collect_images(frames_dir: Path) -> list[Path]:
    return sorted(frames_dir.rglob("*.jpg")) + sorted(frames_dir.rglob("*.png"))


def run_annotation(images: list[Path], ontology_dict: dict, output_dir: Path, conf: float):
    try:
        from autodistill_grounded_sam import GroundedSAM
        from autodistill.detection import CaptionOntology
    except ImportError:
        print("[ERROR] autodistill-grounded-sam 미설치")
        print("  pip install autodistill autodistill-grounded-sam")
        return False

    # 이미지들을 임시 폴더에 ASCII 파일명으로 복사 (cv2 한글경로 미지원)
    tmp_dir = output_dir / "_tmp_input"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    img_map = {}  # ascii_name → 원본 경로
    for idx, img in enumerate(images):
        ascii_name = f"img_{idx:05d}.jpg"
        dest = tmp_dir / ascii_name
        # cv2 한글경로 우회: 바이트로 읽어서 바이트로 쓰기
        import cv2, numpy as np
        raw = cv2.imdecode(np.frombuffer(img.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
        if raw is None:
            continue
        ok, buf = cv2.imencode(".jpg", raw, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if ok:
            dest.write_bytes(buf.tobytes())
            img_map[ascii_name] = img

    class_names = sorted(set(ontology_dict.values()))
    class_to_id = {name: idx for idx, name in enumerate(class_names)}

    print(f"\n  프롬프트 {len(ontology_dict)}개로 {len(images)}장 어노테이션 중...")
    print(f"  클래스: {class_names}")

    model = GroundedSAM(
        ontology=CaptionOntology(ontology_dict),
        box_threshold=conf,
        text_threshold=conf,
    )

    label_dir = output_dir / "labels"
    image_dir = output_dir / "images"
    label_dir.mkdir(parents=True, exist_ok=True)
    image_dir.mkdir(parents=True, exist_ok=True)

    success = 0
    for ascii_name, orig_path in img_map.items():
        tmp_img_path = tmp_dir / ascii_name
        try:
            # autodistill predict()에 문자열 경로 전달
            detections = model.predict(str(tmp_img_path))
        except Exception as e:
            print(f"  [SKIP] {orig_path.name}: {e}")
            continue

        stem = orig_path.stem
        label_path = label_dir / f"{stem}.txt"
        dst_img = image_dir / f"{stem}.jpg"

        # 원본 이미지 복사 (ASCII 우회)
        import cv2, numpy as np
        raw = cv2.imdecode(np.frombuffer(orig_path.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
        if raw is None:
            continue
        h, w = raw.shape[:2]
        ok_enc, buf = cv2.imencode(".jpg", raw, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if ok_enc:
            dst_img.write_bytes(buf.tobytes())

        # YOLO-seg 라벨 생성
        lines = []
        if detections and len(detections) > 0:
            import supervision as sv
            for i in range(len(detections)):
                class_id = int(detections.class_id[i])
                class_name = model.ontology.classes()[class_id]
                yolo_class_id = class_to_id.get(class_name, 0)

                # mask → contour → 정규화 좌표
                if detections.mask is not None and i < len(detections.mask):
                    mask = detections.mask[i].astype(np.uint8)
                    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    for cnt in contours:
                        if cv2.contourArea(cnt) < 50:
                            continue
                        eps = 0.005 * cv2.arcLength(cnt, True)
                        approx = cv2.approxPolyDP(cnt, eps, True)
                        if len(approx) < 3:
                            continue
                        pts = approx.reshape(-1, 2)
                        coords = " ".join(f"{x/w:.6f} {y/h:.6f}" for x, y in pts)
                        lines.append(f"{yolo_class_id} {coords}")
                else:
                    # 마스크 없으면 bbox로 대체
                    x1, y1, x2, y2 = detections.xyxy[i]
                    cx, cy = (x1+x2)/(2*w), (y1+y2)/(2*h)
                    bw, bh = (x2-x1)/w, (y2-y1)/h
                    lines.append(f"{yolo_class_id} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")

        label_path.write_text("\n".join(lines), encoding="utf-8")
        success += 1
        if success % 10 == 0:
            print(f"  {success}/{len(img_map)}장 완료...")

    print(f"  완료: {success}/{len(img_map)}장")
    # 임시 폴더 정리
    shutil.rmtree(tmp_dir, ignore_errors=True)
    return success > 0


def write_data_yaml(output_dir: Path, class_names: list[str]):
    yaml_path = output_dir / "data.yaml"
    yaml_path.write_text(
        f"path: {output_dir.as_posix()}\n"
        f"train: images\n"
        f"val: images\n"
        f"nc: {len(class_names)}\n"
        f"names: {class_names}\n",
        encoding="utf-8",
    )
    print(f"  data.yaml 저장: {yaml_path}")


def main():
    parser = argparse.ArgumentParser(description="GroundedSAM 자동 어노테이션")
    parser.add_argument("--conf", type=float, default=0.30,
                        help="탐지 신뢰도 임계값 (낮을수록 더 많이 탐지, 기본 0.30)")
    parser.add_argument("--mode", choices=["catenary", "vegetation", "all"], default="all",
                        help="어노테이션 대상 (기본: all)")
    args = parser.parse_args()

    images = collect_images(FRAMES_DIR)
    if not images:
        print(f"[ERROR] 프레임 없음: {FRAMES_DIR}")
        print("  먼저 python tools/extract_frames.py 실행")
        return

    print(f"대상 이미지: {len(images)}장")
    print(f"신뢰도 임계값: {args.conf}")

    # 전차선 어노테이션
    if args.mode in ("catenary", "all"):
        cat_out = OUTPUT_DIR
        cat_out.mkdir(parents=True, exist_ok=True)
        print("\n[1/2] 전차선 부품 자동 어노테이션")
        ok = run_annotation(images, CATENARY_ONTOLOGY, cat_out, args.conf)
        if ok:
            class_names = ["catenary_pole", "bracket", "insulator", "clamp", "contact_wire"]
            write_data_yaml(cat_out, class_names)
            print(f"  → {cat_out}")

    # 식생 어노테이션 (도메인 파인튜닝용)
    if args.mode in ("vegetation", "all"):
        veg_out = Path(__file__).parent.parent / "datasets" / "vegetation_domain"
        veg_out.mkdir(parents=True, exist_ok=True)
        print("\n[2/2] 식생 자동 어노테이션")
        ok = run_annotation(images, VEGETATION_ONTOLOGY, veg_out, args.conf)
        if ok:
            class_names = ["high_vegetation", "low_vegetation"]
            write_data_yaml(veg_out, class_names)
            print(f"  → {veg_out}")

    print("\n자동 어노테이션 완료!")
    print("다음 단계:")
    print("  1. datasets/catenary_annotated/ 을 Roboflow에 업로드해서 검수")
    print("  2. 검수 완료 후: python tools/train_catenary.py")
    print("  3. python tools/train_vegetation.py --finetune")


if __name__ == "__main__":
    main()
