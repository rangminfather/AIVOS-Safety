"""
catenary_v4 데이터셋에서 contact_wire(클래스 3)만 추출
→ datasets/catenary_wire (nc=1, class 0)
- train/val 모두 중복 라벨 완전 제거
"""
import shutil
from pathlib import Path

SRC = Path("C:/csh/project/AIVOS-Safety/datasets/catenary_v4")
DST = Path("C:/csh/project/AIVOS-Safety/datasets/catenary_wire")

def extract_split(split):
    (DST / split / "images").mkdir(parents=True, exist_ok=True)
    (DST / split / "labels").mkdir(parents=True, exist_ok=True)

    src_lbs  = SRC / split / "labels"
    src_imgs = SRC / split / "images"
    dst_lbs  = DST / split / "labels"
    dst_imgs = DST / split / "images"

    kept = skipped = deduped = 0
    for lb_file in sorted(src_lbs.glob("*.txt")):
        lines = lb_file.read_text().splitlines()
        seen = set()
        new_lines = []
        for l in lines:
            parts = l.strip().split()
            if not parts or parts[0] != "3":
                continue
            # 좌표를 소수점 4자리로 반올림해서 근사 중복도 제거
            rounded = tuple(round(float(x), 4) for x in parts[1:])
            if rounded in seen:
                deduped += 1
                continue
            seen.add(rounded)
            new_lines.append("0 " + " ".join(f"{x:.6f}" for x in rounded))

        if not new_lines:
            skipped += 1
            continue

        (dst_lbs / lb_file.name).write_text("\n".join(new_lines))
        stem = lb_file.stem
        for ext in [".jpg", ".png"]:
            src_img = src_imgs / (stem + ext)
            if src_img.exists():
                shutil.copy2(src_img, dst_imgs / src_img.name)
                break
        kept += 1

    print(f"[{split}] {kept}장 유지 / {skipped}장 제외(wire없음) / {deduped}개 중복 제거")

extract_split("train")
extract_split("val")

(DST / "data.yaml").write_text(
    f"path: {DST.as_posix()}\n"
    "train: train/images\n"
    "val: val/images\n"
    "nc: 1\n"
    "names: ['contact_wire']\n"
)
print(f"\ndata.yaml 생성 완료 → {DST}")
