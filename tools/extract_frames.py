"""
.ts 영상 파일에서 학습용 프레임을 추출하는 도구.

사용법:
    python tools/extract_frames.py                      # 기본값: 5초마다 1프레임
    python tools/extract_frames.py --interval 3         # 3초마다 1프레임
    python tools/extract_frames.py --max-frames 500     # 최대 500장
    python tools/extract_frames.py --video 죽림          # 특정 영상만
"""

import argparse
import os
import sys
from pathlib import Path

import cv2

VIDEO_DIR = Path(__file__).parent.parent / "backend" / "uploads" / "videos"
OUTPUT_DIR = Path(__file__).parent.parent / "datasets" / "frames"


def extract_frames(video_path: Path, output_dir: Path, interval_sec: float, max_frames: int):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"[ERROR] 열 수 없음: {video_path}")
        return 0

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    step = max(1, int(fps * interval_sec))

    stem = video_path.stem[:30]  # 파일명 30자 제한
    save_dir = output_dir / stem
    save_dir.mkdir(parents=True, exist_ok=True)

    saved = 0
    frame_idx = 0

    print(f"\n[{video_path.name}]")
    print(f"  FPS: {fps:.1f}, 전체 프레임: {total_frames}, 추출 간격: {step}프레임({interval_sec}초)")

    while saved < max_frames:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = cap.read()
        if not ret:
            break

        out_path = save_dir / f"frame_{frame_idx:07d}.jpg"
        # cv2.imwrite는 Windows 한글 경로 미지원 → imencode + write_bytes 사용
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if ok:
            out_path.write_bytes(buf.tobytes())
        saved += 1
        frame_idx += step

        if saved % 50 == 0:
            print(f"  {saved}장 추출됨 ...", end="\r")

    cap.release()
    print(f"  완료: {saved}장 → {save_dir}")
    return saved


def main():
    parser = argparse.ArgumentParser(description="영상 프레임 추출기")
    parser.add_argument("--interval", type=float, default=5.0, help="추출 간격(초), 기본값 5")
    parser.add_argument("--max-frames", type=int, default=800, help="영상당 최대 추출 프레임 수, 기본값 800")
    parser.add_argument("--video", type=str, default=None, help="특정 영상 키워드 필터 (예: 죽림)")
    args = parser.parse_args()

    videos = sorted(VIDEO_DIR.glob("*.ts"))
    if not videos:
        print(f"[ERROR] .ts 파일 없음: {VIDEO_DIR}")
        sys.exit(1)

    if args.video:
        videos = [v for v in videos if args.video in v.name]
        if not videos:
            print(f"[ERROR] '{args.video}' 포함 영상 없음")
            sys.exit(1)

    print(f"대상 영상: {len(videos)}개 | 간격: {args.interval}초 | 최대: {args.max_frames}장/영상")

    total = 0
    for v in videos:
        total += extract_frames(v, OUTPUT_DIR, args.interval, args.max_frames)

    print(f"\n전체 추출 완료: {total}장 → {OUTPUT_DIR}")
    print("\n다음 단계: Roboflow(https://roboflow.com)에 업로드 후 전차선 부품 라벨링")
    print("  클래스: catenary_pole, bracket, insulator, clamp, contact_wire")


if __name__ == "__main__":
    main()
