from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import Base, engine
from app.api.routes import video_sources, analysis_jobs, system, upload, stream, events, roi, snapshot, metrics, recommend, capacity, feedback, roi_proposals, clearance, snapshots, report, camera_probe

from app.models import video_source, analysis_job, event, resource_metric, roi_config  # noqa: F401


Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "message": f"{settings.app_name} backend is running",
        "environment": settings.app_env,
    }


app.include_router(video_sources.router)
app.include_router(analysis_jobs.router)
app.include_router(system.router)
app.include_router(upload.router)
app.include_router(stream.router)
app.include_router(events.router)
app.include_router(roi.router)
app.include_router(snapshot.router)
app.include_router(metrics.router)
app.include_router(recommend.router)
app.include_router(capacity.router)
app.include_router(feedback.router)
app.include_router(roi_proposals.router)
app.include_router(clearance.router)
app.include_router(snapshots.router)
app.include_router(report.router)
app.include_router(camera_probe.router)