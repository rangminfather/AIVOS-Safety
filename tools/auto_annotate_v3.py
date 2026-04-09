"""
v3 데이터 자동 어노테이션 — 웹 수집 + 순회영상

처리 대상:
  - datasets/web_collected/  (25개 폴더, 관련성 낮은 3개 제외)
  - datasets/rail_patrol_frames/ (서브폴더 포함 329장)

출력:
  - datasets/web_annotated/   (images/ + labels/)
  - datasets/patrol_annotated/ (images/ + labels/)

다음 단계: python tools/retrain_v3.py
"""

import os
import shutil
from pathlib import Path
import cv2
import numpy as np

# HuggingFace 온라인 버전 체크 비활성화 (인터넷 없어도 캐시 모델 바로 사용)
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

ROOT = Path(__file__).parent.parent
WEB_DIR     = ROOT / "datasets" / "web_collected"
PATROL_DIR  = ROOT / "datasets" / "rail_patrol_frames"
WEB_OUT     = ROOT / "datasets" / "web_annotated"
PATROL_OUT  = ROOT / "datasets" / "patrol_annotated"

# ── 제외 폴더 (관련성 낮음 / 오탐 위험) ──────────────────────────────────────
SKIP_FOLDERS = {
    "fence_near_railway",       # 울타리 — 탐지 대상 아님
    "green_sign_near_railway",  # 녹색 표지판 — 식생으로 오탐 위험
    "shadow_on_railway_track",  # 그림자 — 탐지 대상 아님
}

# ── 폴더별 어노테이션 모드 ────────────────────────────────────────────────────
# "veg"  = 식생 온톨로지만
# "cat"  = 전차선 온톨로지만
# "both" = 식생 + 전차선 혼합
FOLDER_MODE = {
    "backlit_tree_branches":           "veg",
    "blurry_vegetation_outdoor":       "veg",
    "branch_touching_overhead_wire":   "both",
    "branches_near_power_lines":       "both",
    "occluded_vegetation":             "veg",
    "overhead_line_equipment_railway": "cat",
    "overhead_line_vegetation":        "both",
    "railway_catenary_structure":      "cat",
    "railway_cctv_view_vegetation":    "both",
    "railway_line_cctv":               "both",
    "railway_mast_and_wires":          "both",
    "railway_overgrown_vegetation":    "veg",
    "railway_pole_silhouette":         "cat",
    "small_branches_far_away":         "veg",
    "trackside_vegetation":            "veg",
    "train_track_surveillance_camera": "both",
    "tree_branches_against_sky":       "veg",
    "tree_branches_crossing_wires":    "both",
    "vegetation_in_low_light":         "veg",
    "vegetation_near_railway_line":    "veg",
    "vegetation_over_railway_track":   "veg",
    "전차선_주변_나뭇가지":               "both",
}

# ── 온톨로지 정의 ─────────────────────────────────────────────────────────────
VEG_ONTOLOGY = {
    "tree branch":                "high_vegetation",
    "branch near wire":           "high_vegetation",
    "branch touching wire":       "high_vegetation",
    "fallen tree":                "high_vegetation",
    "tree":                       "high_vegetation",
    "tall tree":                  "high_vegetation",
    "bush":                       "low_vegetation",
    "shrub":                      "low_vegetation",
    "grass":                      "low_vegetation",
    "weed":                       "low_vegetation",
    "trackside vegetation":       "low_vegetation",
    "overgrown vegetation":       "low_vegetation",
}

CAT_ONTOLOGY = {
    "electric pole":              "catenary_pole",
    "utility pole":               "catenary_pole",
    "railway mast":               "catenary_pole",
    "steel pole":                 "catenary_pole",
    "overhead contact wire":      "contact_wire",
    "catenary wire":              "contact_wire",
    "electric wire":              "contact_wire",
    "bracket arm":                "bracket",
    "cantilever bracket":         "bracket",
    "insulator":                  "insulator",
    "clamp":                      "clamp",
}

BOTH_ONTOLOGY = {**VEG_ONTOLOGY, **CAT_ONTOLOGY}

# ── 통합 클래스 (전차선 + 식생) ──────────────────────────────────────────────
ALL_CLASS_NAMES = sorted(set(
    list(VEG_ONTOLOGY.values()) + list(CAT_ONTOLOGY.values())
))
# ['bracket', 'catenary_pole', 'clamp', 'contact_wire',
#  'high_vegetation', 'insulator', 'low_vegetation']


def get_images(src_dir: Path) -> list[Path]:
    imgs = []
    for ext in ["*.jpg", "*.jpeg", "*.png", "*.webp", "*.JPG", "*.PNG"]:
        imgs.extend(src_dir.rglob(ext))
    return sorted(set(imgs))


def annotate_images(
    images: list[Path],
    ontology_dict: dict,
    out_dir: Path,
    prefix: str,
    conf: float = 0.22,
):
    try:
        from autodistill_grounded_sam import GroundedSAM
        from autodistill.detection import CaptionOntology
    except ImportError:
        print("[ERROR] pip install autodistill autodistill-grounded-sam")
        return 0

    class_names = ALL_CLASS_NAMES
    class_to_id = {c: i for i, c in enumerate(class_names)}

    label_dir = out_dir / "labels"
    image_dir = out_dir / "images"
    label_dir.mkdir(parents=True, exist_ok=True)
    image_dir.mkdir(parents=True, exist_ok=True)

    tmp_dir = out_dir / "_tmp"
    tmp_dir.mkdir(exist_ok=True)

    # ASCII 파일명으로 임시 복사
    img_map: dict[str, Path] = {}
    for idx, p in enumerate(images):
        ascii_name = f"{prefix}_{idx:05d}.jpg"
        raw = cv2.imdecode(np.frombuffer(p.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        if raw is None:
            continue
        ok, buf = cv2.imencode(".jpg", raw, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if ok:
            (tmp_dir / ascii_name).write_bytes(buf.tobytes())
            img_map[ascii_name] = p

    model = GroundedSAM(
        ontology=CaptionOntology(ontology_dict),
        box_threshold=conf,
        text_threshold=conf,
    )

    success = 0
    for ascii_name, orig_path in img_map.items():
        try:
            detections = model.predict(str(tmp_dir / ascii_name))
        except Exception as e:
            print(f"  [SKIP] {orig_path.name[:40]}: {e}")
            continue

        raw = cv2.imdecode(np.frombuffer(orig_path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        if raw is None:
            continue
        h, w = raw.shape[:2]

        stem = f"{prefix}_{success:05d}"
        ok_enc, buf = cv2.imencode(".jpg", raw, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if ok_enc:
            (image_dir / f"{stem}.jpg").write_bytes(buf.tobytes())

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
                        eps    = 0.005 * cv2.arcLength(cnt, True)
                        approx = cv2.approxPolyDP(cnt, eps, True)
                        if len(approx) < 3:
                            continue
                        pts    = approx.reshape(-1, 2)
                        coords = " ".join(f"{x/w:.6f} {y/h:.6f}" for x, y in pts)
                        lines.append(f"{yolo_id} {coords}")
                else:
                    x1, y1, x2, y2 = detections.xyxy[i]
                    cx, cy = (x1+x2)/(2*w), (y1+y2)/(2*h)
                    bw, bh = (x2-x1)/w,     (y2-y1)/h
                    lines.append(f"{yolo_id} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")

        (label_dir / f"{stem}.txt").write_text("\n".join(lines), encoding="utf-8")
        success += 1
        if success % 20 == 0:
            print(f"    {success}/{len(img_map)}장 완료...")

    shutil.rmtree(tmp_dir, ignore_errors=True)
    return success


def write_yaml(out_dir: Path):
    (out_dir / "data.yaml").write_text(
        f"path: {out_dir.as_posix()}\n"
        f"train: images\nval: images\n"
        f"nc: {len(ALL_CLASS_NAMES)}\nnames: {ALL_CLASS_NAMES}\n",
        encoding="utf-8",
    )


def main():
    # ── 1. 웹 수집 어노테이션 ─────────────────────────────────────────────────
    print("\n[1/2] 웹 수집 이미지 어노테이션")
    WEB_OUT.mkdir(parents=True, exist_ok=True)
    web_total = 0

    for folder in sorted(WEB_DIR.iterdir()):
        if not folder.is_dir():
            continue
        fname = folder.name
        if fname in SKIP_FOLDERS:
            print(f"  SKIP: {fname}")
            continue

        mode = FOLDER_MODE.get(fname, "both")
        ontology = {"veg": VEG_ONTOLOGY, "cat": CAT_ONTOLOGY, "both": BOTH_ONTOLOGY}[mode]

        imgs = get_images(folder)
        if not imgs:
            continue

        print(f"  [{mode.upper():4s}] {fname}: {len(imgs)}장")
        n = annotate_images(imgs, ontology, WEB_OUT, f"web_{fname[:20]}")
        web_total += n

    write_yaml(WEB_OUT)
    print(f"  웹 수집 완료: {web_total}장 → {WEB_OUT}")

    # ── 2. 순회영상 어노테이션 ────────────────────────────────────────────────
    print("\n[2/2] 순회영상 프레임 어노테이션 (전차선+식생 혼합)")
    PATROL_OUT.mkdir(parents=True, exist_ok=True)

    patrol_imgs = get_images(PATROL_DIR)
    print(f"  대상: {len(patrol_imgs)}장 (서브폴더 포함)")
    n = annotate_images(patrol_imgs, BOTH_ONTOLOGY, PATROL_OUT, "patrol", conf=0.25)

    write_yaml(PATROL_OUT)
    print(f"  순회영상 완료: {n}장 → {PATROL_OUT}")

    print(f"\n=== 전체 완료: 웹 {web_total}장 + 순회 {n}장 ===")
    print("다음 단계: python tools/retrain_v3.py")


if __name__ == "__main__":
    main()
