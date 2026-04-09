import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.video_source import VideoSource
from app.models.analysis_job import AnalysisJob
from app.schemas.analysis_job import AnalysisJobCreate, AnalysisJobResponse
from app.workers import job_runner
from app.workers import video_ingest
from app.services.metrics_collector import start_collection, stop_collection

router = APIRouter(prefix="/analysis-jobs", tags=["analysis-jobs"])


@router.get("/", response_model=list[AnalysisJobResponse])
def list_analysis_jobs(db: Session = Depends(get_db)):
    return db.query(AnalysisJob).order_by(AnalysisJob.id.desc()).all()


@router.post("/", response_model=AnalysisJobResponse)
def create_analysis_job(payload: AnalysisJobCreate, db: Session = Depends(get_db)):
    source = db.query(VideoSource).filter(VideoSource.id == payload.video_source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Video source not found")

    recommended = payload.recommended_models or ["object_detection"]
    selected = payload.selected_models or recommended

    job = AnalysisJob(
        video_source_id=payload.video_source_id,
        name=payload.name,
        status="idle",
        selected_models=json.dumps(selected, ensure_ascii=False),
        recommended_models=json.dumps(recommended, ensure_ascii=False),
        started_at=None,
        stopped_at=None,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.post("/{job_id}/start", response_model=AnalysisJobResponse)
async def start_analysis_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    if job.status == "running":
        raise HTTPException(status_code=400, detail="Job is already running")

    job.status = "running"
    job.started_at = datetime.utcnow()
    job.stopped_at = None
    db.commit()
    db.refresh(job)

    source = job.video_source
    source_url = source.rtsp_url if source.source_type == "rtsp" else source.file_path

    # 선택된 모델 목록 파싱 (Step 18~: 모델별 전처리 분기용)
    selected_models: list[str] = ["object_detection"]
    if job.selected_models:
        try:
            selected_models = json.loads(job.selected_models)
        except Exception:
            pass

    job_runner.start_job_task(job_id, source.source_type, source_url, selected_models)
    start_collection(job_id)  # Step 14: 자원 수집 시작

    return job


@router.post("/{job_id}/stop", response_model=AnalysisJobResponse)
async def stop_analysis_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    if job.status != "running":
        raise HTTPException(status_code=400, detail="Job is not running")

    job_runner.stop_job_task(job_id)
    stop_collection(job_id)  # Step 14: 자원 수집 중지

    job.status = "stopped"
    job.stopped_at = datetime.utcnow()
    db.commit()
    db.refresh(job)

    return job


@router.delete("/{job_id}", status_code=204)
def delete_analysis_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    if job.status == "running":
        raise HTTPException(status_code=400, detail="실행 중인 작업은 삭제할 수 없습니다. 먼저 중지하세요.")
    db.delete(job)
    db.commit()


@router.get("/running", response_model=list[int])
def list_running_jobs():
    """현재 메모리에서 실행 중인 job_id 목록"""
    return job_runner.get_running_job_ids()


class UpdateModelsRequest(BaseModel):
    models: list[str]
    tags: list[str] = []   # 확정된 장면 태그 (참고용 저장)


@router.patch("/{job_id}/models", status_code=200)
def update_job_models(job_id: int, req: UpdateModelsRequest, db: Session = Depends(get_db)):
    """SceneWizard 완료 후 선택된 모델·태그 저장. 아직 시작 전 idle 상태에서 호출."""
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    job.selected_models = json.dumps(req.models, ensure_ascii=False)
    # 태그는 recommended_models 필드에 임시 저장 (별도 칼럼 없음)
    if req.tags:
        job.recommended_models = json.dumps(req.tags, ensure_ascii=False)
    db.commit()
    return {"job_id": job_id, "models": req.models, "tags": req.tags}


@router.post("/{job_id}/pause", status_code=200)
def pause_analysis_job(job_id: int, db: Session = Depends(get_db)):
    """실행 중인 job 일시정지 (루프는 유지, 프레임 전진 중단)."""
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    if job.status != "running":
        raise HTTPException(status_code=400, detail="실행 중인 작업만 일시정지할 수 있습니다.")
    video_ingest.pause_job(job_id)
    return {"job_id": job_id, "paused": True}


@router.post("/{job_id}/resume", status_code=200)
def resume_analysis_job(job_id: int, db: Session = Depends(get_db)):
    """일시정지된 job 재개."""
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    video_ingest.resume_job(job_id)
    return {"job_id": job_id, "paused": False}


@router.post("/{job_id}/seek", status_code=200)
def seek_analysis_job(
    job_id: int,
    frame: int = Query(..., ge=0, description="이동할 프레임 번호"),
    db: Session = Depends(get_db),
):
    """업로드 파일 소스에서 특정 프레임으로 이동."""
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    if job.video_source.source_type != "upload":
        raise HTTPException(status_code=400, detail="파일 소스만 탐색 가능합니다.")
    video_ingest.request_seek(job_id, frame)
    return {"job_id": job_id, "seek_frame": frame}


@router.get("/{job_id}/thumbnail")
def get_job_thumbnail(
    job_id: int,
    pos: float = Query(0.5, ge=0.0, le=1.0, description="상대 위치 (0.0~1.0)"),
    db: Session = Depends(get_db),
):
    """영상 파일의 특정 위치 썸네일 반환 (JPEG)."""
    import cv2 as _cv2
    from fastapi.responses import Response

    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404)

    source = job.video_source
    if source.source_type != "upload" or not source.file_path:
        raise HTTPException(status_code=400, detail="파일 소스만 지원합니다.")

    cap = _cv2.VideoCapture(source.file_path)
    if not cap.isOpened():
        raise HTTPException(status_code=500, detail="영상 파일 열기 실패")
    try:
        total = int(cap.get(_cv2.CAP_PROP_FRAME_COUNT))
        target = min(max(0, int(total * pos)), total - 1) if total > 0 else 0
        cap.set(_cv2.CAP_PROP_POS_FRAMES, target)
        ret, frame = cap.read()
        if not ret:
            raise HTTPException(status_code=500, detail="프레임 읽기 실패")
        # 썸네일 크기 축소 (240×135)
        h, w = frame.shape[:2]
        tw, th = 240, int(240 * h / w)
        frame = _cv2.resize(frame, (tw, th))
        _, buf = _cv2.imencode(".jpg", frame, [_cv2.IMWRITE_JPEG_QUALITY, 65])
        return Response(content=buf.tobytes(), media_type="image/jpeg")
    finally:
        cap.release()


def _infer_scene_type(models: list[str], recent_msgs: str) -> str:
    """최근 탐지 메시지 + 활성 모델로 장면 유형 추론."""
    m = recent_msgs.lower()
    if "낙석" in m or "rock" in m or "산사태" in m or "ladnslide" in m:
        return "낙석·수목 위험 구간"
    if "식생" in m or "vegetation" in m or "이격" in m:
        return "철도 식생 이격 구간"
    if "전차선" in m or "wire" in m or "catenary" in m:
        return "철도 전차선 구간"
    if "침범" in m or "intrusion" in m:
        return "ROI 침범 감시"
    if "person" in m or "사람" in m:
        return "인원 침입 감시"
    if "car" in m or "truck" in m or "train" in m:
        return "차량·철도 감시"
    # 모델 기반 추론
    ml = " ".join(models)
    if "catenary" in ml:
        return "철도 전차선 구간"
    if "rock" in ml or "tree" in ml:
        return "낙석·수목 위험 구간"
    if "vegetation" in ml:
        return "철도 식생 이격 구간"
    return "일반 감시"


@router.get("/{job_id}/cell-stats")
def get_cell_stats(job_id: int, db: Session = Depends(get_db)):
    """
    모니터링 셀용 실시간 분석 요약.
    - clearance_level: 최신 이격 등급
    - scene_type: 탐지 내용 기반 장면 유형
    - active_models: 활성 모델 목록
    - logs: 최신 이벤트 15건
    """
    from app.models.event import Event

    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")

    # 활성 모델 파싱
    selected_models: list[str] = []
    if job.selected_models:
        try:
            selected_models = json.loads(job.selected_models)
        except Exception:
            pass

    # 최신 clearance 이벤트 → 등급 판별
    latest_cl = (
        db.query(Event)
        .filter(Event.job_id == job_id, Event.event_type == "clearance")
        .order_by(Event.id.desc())
        .first()
    )
    clearance_level = "SAFE"
    if latest_cl:
        if latest_cl.event_level == "critical":
            clearance_level = "CONTACT"
        elif latest_cl.message and "임박" in latest_cl.message:
            clearance_level = "CRITICAL"
        else:
            clearance_level = "WARNING"

    # 최근 이벤트 15건 (로그용)
    recent = (
        db.query(Event)
        .filter(Event.job_id == job_id)
        .order_by(Event.id.desc())
        .limit(15)
        .all()
    )

    # 장면 유형: wizard 확정 태그 우선, 없으면 모델 기반 추론
    scene_type = "일반 감시"
    if job.recommended_models:
        try:
            wizard_tags = json.loads(job.recommended_models)
            # 태그 목록이면 장면 추론 (모델 목록이 아닌 경우)
            if wizard_tags and not any(m in wizard_tags for m in ["object_detection", "catenary", "vegetation", "rock_tree"]):
                tag_set = set(wizard_tags)
                if "전차선" in tag_set or "전철주" in tag_set:
                    scene_type = "철도 전차선 구간"
                elif "식생" in tag_set:
                    scene_type = "철도 식생 이격 구간"
                elif "낙석" in tag_set or "수목" in tag_set:
                    scene_type = "낙석·수목 위험 구간"
                elif "인원" in tag_set:
                    scene_type = "인원 침입 감시"
                elif "차량" in tag_set:
                    scene_type = "차량 감시"
                elif "철도" in tag_set or "트랙" in tag_set:
                    scene_type = "철도 일반 감시"
                else:
                    scene_type = "·".join(wizard_tags[:3]) if wizard_tags else "일반 감시"
            else:
                scene_type = _infer_scene_type(selected_models, "")
        except Exception:
            scene_type = _infer_scene_type(selected_models, "")
    else:
        scene_type = _infer_scene_type(selected_models, "")

    logs = [
        {
            "id": e.id,
            "type": e.event_type,
            "level": e.event_level,
            "message": e.message,
            "time": e.created_at.strftime("%H:%M:%S") if e.created_at else "",
        }
        for e in recent
    ]

    return {
        "job_id": job_id,
        "name": job.name,
        "status": job.status,
        "clearance_level": clearance_level,
        "scene_type": scene_type,
        "active_models": selected_models,
        "logs": logs,
        "media_info": video_ingest.get_media_info(job_id),  # None이면 아직 미실행
    }
