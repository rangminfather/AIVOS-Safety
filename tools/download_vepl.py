"""
VEPL 데이터셋 다운로드 도구.
출처: Zenodo DOI 10.5281/zenodo.7800234
라이선스: CC-BY 4.0

사용법:
    python tools/download_vepl.py
"""

import os
import sys
import urllib.request
import zipfile
from pathlib import Path

ZENODO_RECORD = "7800234"
ZENODO_API = f"https://zenodo.org/api/records/{ZENODO_RECORD}"
OUTPUT_DIR = Path(__file__).parent.parent / "datasets" / "vepl"


def download_with_progress(url: str, dest: Path):
    def _progress(count, block_size, total_size):
        pct = min(int(count * block_size * 100 / total_size), 100)
        bar = "#" * (pct // 2)
        print(f"\r  [{bar:<50}] {pct}%", end="", flush=True)

    urllib.request.urlretrieve(url, dest, reporthook=_progress)
    print()


def main():
    import json

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Zenodo 레코드 조회 중: {ZENODO_API}")
    try:
        with urllib.request.urlopen(ZENODO_API) as resp:
            record = json.loads(resp.read())
    except Exception as e:
        print(f"[ERROR] Zenodo API 접근 실패: {e}")
        print("수동 다운로드: https://zenodo.org/record/7800234")
        sys.exit(1)

    files = record.get("files", [])
    if not files:
        print("[ERROR] 파일 목록 없음. 수동 다운로드 필요:")
        print("  https://zenodo.org/record/7800234")
        sys.exit(1)

    print(f"\n사용 가능한 파일 ({len(files)}개):")
    for f in files:
        size_mb = f.get("size", 0) / 1024 / 1024
        print(f"  - {f['key']} ({size_mb:.1f} MB)")

    for f in files:
        fname = f["key"]
        url = f["links"]["self"]
        dest = OUTPUT_DIR / fname

        if dest.exists():
            print(f"\n[SKIP] 이미 존재: {fname}")
            continue

        print(f"\n다운로드: {fname}")
        download_with_progress(url, dest)

        # zip 파일이면 압축 해제
        if fname.endswith(".zip"):
            print(f"  압축 해제 중 ...")
            with zipfile.ZipFile(dest, "r") as zf:
                zf.extractall(OUTPUT_DIR)
            print(f"  완료 → {OUTPUT_DIR}")

    print(f"\nVEPL 다운로드 완료: {OUTPUT_DIR}")
    print("다음 단계: python tools/convert_vepl.py")


if __name__ == "__main__":
    main()
