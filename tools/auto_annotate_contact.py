"""
사고 현장 접촉 사진 전용 자동 어노테이션.
측면 시점, 전차선에 식생이 닿은 장면 특화 프롬프트.

출력: datasets/contact_annotated/ (YOLO-seg 포맷)
  → catenary_v2 재학습 + vegetation 파인튜닝에 투입
"""

import sys
from pathlib import Path
import cv2
import numpy as np

CONTACT_DIR = Path(__file__).parent.parent / "datasets" / "contact_samples"
OUTPUT_DIR  = Path(__file__).parent.parent / "datasets" / "contact_annotated"

# 측면 사고 현장 특화 프롬프트
CONTACT_ONTOLOGY = {
    # 전차선 구성요소
    "overhead electric wire":         "contact_wire",
    "catenary wire":                  "contact_wire",
    "power line wire":                "contact_wire",
    "overhead contact line":          "contact_wire",
    "electric cable":                 "contact_wire",
    "utility pole":                   "catenary_pole",
    "electric pole":                  "catenary_pole",
    "steel support pole":             "catenary_pole",
    # 식생 (사고 현장 측면에서 자주 보이는 유형)
    "tree branch touching wire":      "high_vegetation",
    "tree":                           "high_vegetation",
    "branch":                         "high_vegetation",
    "fallen tree":                    "high_vegetation",
    "bush":                           "low_vegetation",
    "shrub":                          "low_vegetation",
    "vine":                           "low_vegetation",
    "weed":                           "low_vegetation",
}

CLASS_NAMES = sorted(set(CONTACT_ONTOLOGY.values()))


def main():
    try:
        from autodistill_grounded_sam import GroundedSAM
        from autodistill.detection import CaptionOntology
    except ImportError:
        print("[ERROR] pip install autodistill autodistill-grounded-sam")
        return

    samples = sorted(CONTACT_DIR.glob("*.png")) + sorted(CONTACT_DIR.glob("*.jpg"))
    if not samples:
        print(f"[ERROR] 이미지 없음: {CONTACT_DIR}")
        return

    print(f"대상: {len(samples)}장 (사고현장 접촉 사진)")
    print(f"클래스: {CLASS_NAMES}")

    class_to_id = {c: i for i, c in enumerate(CLASS_NAMES)}

    model = GroundedSAM(
        ontology=CaptionOntology(CONTACT_ONTOLOGY),
        box_threshold=0.20,   # 낮게 설정 — 접촉 장면은 와이어가 식생에 가려져 conf 낮을 수 있음
        text_threshold=0.20,
    )

    label_dir = OUTPUT_DIR / "labels"
    image_dir = OUTPUT_DIR / "images"
    label_dir.mkdir(parents=True, exist_ok=True)
    image_dir.mkdir(parents=True, exist_ok=True)

    # ASCII 임시 폴더
    tmp_dir = OUTPUT_DIR / "_tmp"
    tmp_dir.mkdir(exist_ok=True)

    # ASCII 이름으로 복사
    img_map = {}
    for idx, p in enumerate(samples):
        ascii_name = f"contact_{idx:05d}.jpg"
        raw = cv2.imdecode(np.frombuffer(p.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        if raw is None:
            continue
        ok, buf = cv2.imencode(".jpg", raw, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if ok:
            (tmp_dir / ascii_name).write_bytes(buf.tobytes())
            img_map[ascii_name] = p

    success = 0
    for ascii_name, orig_path in img_map.items():
        tmp_path = tmp_dir / ascii_name
        try:
            detections = model.predict(str(tmp_path))
        except Exception as e:
            print(f"  [SKIP] {orig_path.name[:40]}: {e}")
            continue

        raw = cv2.imdecode(np.frombuffer(orig_path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        if raw is None:
            continue
        h, w = raw.shape[:2]

        stem = f"contact_{success:05d}"
        dst_img  = image_dir / f"{stem}.jpg"
        dst_label = label_dir / f"{stem}.txt"

        ok_enc, buf = cv2.imencode(".jpg", raw, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if ok_enc:
            dst_img.write_bytes(buf.tobytes())

        lines = []
        if detections and len(detections) > 0:
            for i in range(len(detections)):
                cls_id   = int(detections.class_id[i])
                cls_name = model.ontology.classes()[cls_id]
                yolo_id  = class_to_id.get(cls_name, 0)

                if detections.mask is not None and i < len(detections.mask):
                    mask = detections.mask[i].astype(np.uint8)
                    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    for cnt in contours:
                        if cv2.contourArea(cnt) < 30:
                            continue
                        eps   = 0.005 * cv2.arcLength(cnt, True)
                        approx = cv2.approxPolyDP(cnt, eps, True)
                        if len(approx) < 3:
                            continue
                        pts   = approx.reshape(-1, 2)
                        coords = " ".join(f"{x/w:.6f} {y/h:.6f}" for x, y in pts)
                        lines.append(f"{yolo_id} {coords}")
                else:
                    x1, y1, x2, y2 = detections.xyxy[i]
                    cx, cy = (x1+x2)/(2*w), (y1+y2)/(2*h)
                    bw, bh = (x2-x1)/w,     (y2-y1)/h
                    lines.append(f"{yolo_id} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")

        dst_label.write_text("\n".join(lines), encoding="utf-8")
        success += 1
        if success % 10 == 0:
            print(f"  {success}/{len(img_map)}장 완료...")

    import shutil
    shutil.rmtree(tmp_dir, ignore_errors=True)

    # data.yaml
    yaml = OUTPUT_DIR / "data.yaml"
    yaml.write_text(
        f"path: {OUTPUT_DIR.as_posix()}\n"
        f"train: images\nval: images\n"
        f"nc: {len(CLASS_NAMES)}\nnames: {CLASS_NAMES}\n",
        encoding="utf-8",
    )

    print(f"\n완료: {success}장 → {OUTPUT_DIR}")
    print(f"클래스 매핑: {list(enumerate(CLASS_NAMES))}")
    print("\n다음 단계: python tools/retrain_with_contact.py")


if __name__ == "__main__":
    main()
