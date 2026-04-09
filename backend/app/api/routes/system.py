from fastapi import APIRouter

from app.core.config import settings
from app.schemas.system import SystemStatusRead
from app.services.resource_monitor_service import get_current_metrics

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/status", response_model=SystemStatusRead)
def get_system_status():
    usage = get_current_metrics()
    return SystemStatusRead(
        app_name=settings.app_name,
        environment=settings.app_env,
        cpu_percent=usage["cpu_percent"],
        memory_percent=usage["memory_percent"],
        gpu_percent=usage["gpu_percent"],
        vram_percent=usage["vram_percent"],
        temperature=usage["temperature"],
    )