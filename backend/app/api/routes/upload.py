"""
영상 파일 업로드 및 폴더 스캔 API

POST /upload/video
- 파일 업로드
- uploads/videos/에 저장
- VideoSource 자동 등록

GET /upload/list
- uploads/videos/ 폴더 내 영상 목록
- 등록 여부 함께 반환

POST /upload/scan
- uploads/videos/ 폴더를 스캔해
- DB에 없는 파일을 일괄 등록
"""

import re
from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
import app.models  # noqa: F401
from app.models.video_source import VideoSource
from app.schemas.video_source import VideoSourceRead

router = APIRouter(prefix="/upload", tags=["upload"])

UPLOAD_DIR = Path(settings.upload_dir)
ALLOWED_EXT = set(settings.allowed_video_extensions)


def _ensure_upload_dir() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _safe_filename(name: str) -> str:
    """공백과 특수문자를 정리한 안전한 파일명을 만든다."""
    return re.sub(r"[^\w가-힣.\-]", "_", name)


def _unique_path(filename: str) -> Path:
    """동일 파일명이 있으면 뒤에 숫자를 붙여 중복을 피한다."""
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    candidate = UPLOAD_DIR / filename
    counter = 1
    while candidate.exists():
        candidate = UPLOAD_DIR / f"{stem}_{counter}{suffix}"
        counter += 1
    return candidate


def _register_file(path: Path, db: Session) -> VideoSource | None:
    """파일 경로를 VideoSource로 등록한다. 이미 있으면 None."""
    rel_path = str(path).replace("\\", "/")
    existing = db.query(VideoSource).filter(VideoSource.file_path == rel_path).first()
    if existing:
        return None

    source = VideoSource(
        name=path.stem,
        source_type="upload",
        file_path=rel_path,
        is_active=True,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@router.post("/video", response_model=VideoSourceRead)
async def upload_video(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(
            status_code=400,
            detail=f"지원하지 않는 파일 형식입니다. 사용 가능: {', '.join(sorted(ALLOWED_EXT))}",
        )

    _ensure_upload_dir()
    safe_name = _safe_filename(file.filename or "upload")
    save_path = _unique_path(safe_name)

    async with aiofiles.open(save_path, "wb") as f:
        while chunk := await file.read(1024 * 1024):
            await f.write(chunk)

    source = _register_file(save_path, db)
    if source is None:
        raise HTTPException(status_code=409, detail="이미 등록된 파일입니다.")

    return source


@router.get("/list")
def list_upload_files(db: Session = Depends(get_db)):
    """uploads/videos 폴더 목록과 등록 여부를 반환한다."""
    _ensure_upload_dir()
    result = []

    for file_path in sorted(UPLOAD_DIR.iterdir()):
        if file_path.suffix.lower() not in ALLOWED_EXT:
            continue
        rel_path = str(file_path).replace("\\", "/")
        source = db.query(VideoSource).filter(VideoSource.file_path == rel_path).first()
        result.append(
            {
                "filename": file_path.name,
                "path": rel_path,
                "size_mb": round(file_path.stat().st_size / (1024 * 1024), 1),
                "registered": source is not None,
                "source_id": source.id if source else None,
                "source_name": source.name if source else None,
            }
        )

    return result


@router.post("/scan", response_model=list[VideoSourceRead])
def scan_existing_videos(db: Session = Depends(get_db)):
    """
    uploads/videos 폴더를 스캔해
    DB에 없는 영상 파일을 일괄 등록한다.
    """
    _ensure_upload_dir()
    registered: list[VideoSource] = []

    for file_path in sorted(UPLOAD_DIR.iterdir()):
        if file_path.suffix.lower() not in ALLOWED_EXT:
            continue
        source = _register_file(file_path, db)
        if source:
            registered.append(source)

    return registered
