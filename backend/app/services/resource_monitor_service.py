"""
자원 모니터링 서비스

- get_current_metrics() : CPU / 메모리 / GPU 사용률 / VRAM / 온도 수집
- GPU: nvidia-ml-py (pynvml) 사용, 없으면 None
"""

import logging
import psutil

logger = logging.getLogger(__name__)

# GPU 초기화 (한 번만)
_nvml_ok = False
try:
    import pynvml
    pynvml.nvmlInit()
    _nvml_ok = True
    logger.info("[ResourceMonitor] NVML 초기화 성공")
except Exception as e:
    logger.warning(f"[ResourceMonitor] GPU 모니터링 불가: {e}")


def get_current_metrics() -> dict:
    """현재 시스템 자원 사용률 반환 (동기 함수)."""
    cpu = psutil.cpu_percent(interval=0.2)
    mem = psutil.virtual_memory().percent

    gpu_percent = vram_percent = temperature = None

    if _nvml_ok:
        try:
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            util   = pynvml.nvmlDeviceGetUtilizationRates(handle)
            mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            temp   = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)

            gpu_percent  = float(util.gpu)
            vram_percent = round(mem_info.used / mem_info.total * 100, 1)
            temperature  = float(temp)
        except Exception as e:
            logger.debug(f"[ResourceMonitor] GPU 수집 오류: {e}")

    return {
        "cpu_percent":    cpu,
        "memory_percent": mem,
        "gpu_percent":    gpu_percent,
        "vram_percent":   vram_percent,
        "temperature":    temperature,
    }
