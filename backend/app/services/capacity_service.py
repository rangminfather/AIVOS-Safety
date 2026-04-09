"""
Step 16 — 채널 수 / 부하 예측

get_capacity() → 서버 스펙 + 모델 프로파일 + 가용 채널 수 계산

계산 기준 (보수적 추정):
  - VRAM 한계 우선 (GPU 서버에서 VRAM이 가장 빠듯한 자원)
  - GPU % 한계 보조
  - CPU % 한계 보조
  - 세 가지 중 가장 작은 값이 max_additional_channels
"""

import logging
import psutil

logger = logging.getLogger(__name__)

# ── 모델별 채널당 자원 소비 추정치 ──────────────────────────────────────
# (실측값 아닌 보수적 추정 — 실제 프로파일링 후 조정 권장)
MODEL_PROFILES: dict[str, dict] = {
    "object_detection": {
        "label": "YOLO 객체 탐지",
        "gpu_percent": 15.0,   # 채널당 GPU 점유율 %
        "vram_mb": 400.0,      # 채널당 VRAM 사용량 MB (yolov8n 모델 로드 포함)
        "cpu_percent": 8.0,    # 채널당 CPU 점유율 %
    },
    "roi_intrusion": {
        "label": "ROI 침범 감지",
        "gpu_percent": 0.0,    # CPU 연산 (polygon test)
        "vram_mb": 0.0,
        "cpu_percent": 3.0,
    },
    "night_mode": {
        "label": "야간 모드 (CLAHE)",
        "gpu_percent": 2.0,
        "vram_mb": 50.0,
        "cpu_percent": 5.0,
    },
    "high_res_tile": {
        "label": "고해상도 타일링",
        "gpu_percent": 30.0,
        "vram_mb": 800.0,
        "cpu_percent": 12.0,
    },
    "person_focus": {
        "label": "사람 특화 탐지",
        "gpu_percent": 15.0,
        "vram_mb": 400.0,
        "cpu_percent": 8.0,
    },
}

# 시스템 예약분 (OS + 백엔드 프로세스 자체 소비)
_RESERVED_GPU_PERCENT = 10.0
_RESERVED_VRAM_MB = 500.0
_RESERVED_CPU_PERCENT = 15.0


def _get_server_specs() -> dict:
    """서버 하드웨어 스펙 수집."""
    cpu_count = psutil.cpu_count(logical=True) or 1
    total_ram_mb = psutil.virtual_memory().total / (1024 ** 2)

    total_vram_mb: float | None = None
    gpu_name: str | None = None

    try:
        import pynvml
        pynvml.nvmlInit()
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
        gpu_name = pynvml.nvmlDeviceGetName(handle)
        total_vram_mb = mem_info.total / (1024 ** 2)
    except Exception:
        pass

    return {
        "cpu_cores": cpu_count,
        "total_ram_mb": round(total_ram_mb),
        "total_vram_mb": round(total_vram_mb) if total_vram_mb else None,
        "gpu_name": gpu_name,
    }


def _sum_profile(model_ids: list[str]) -> dict:
    """model_id 목록의 채널당 합산 자원 소비."""
    gpu = vram = cpu = 0.0
    for mid in model_ids:
        p = MODEL_PROFILES.get(mid, {})
        gpu  += p.get("gpu_percent", 0.0)
        vram += p.get("vram_mb", 0.0)
        cpu  += p.get("cpu_percent", 0.0)
    return {"gpu_percent": gpu, "vram_mb": vram, "cpu_percent": cpu}


def get_capacity(running_jobs: list[dict]) -> dict:
    """
    Parameters
    ----------
    running_jobs : list of {"job_id": int, "model_ids": list[str]}
        현재 실행 중인 작업과 해당 모델 목록

    Returns
    -------
    dict with keys:
        server_specs, model_profiles, running_channels, max_channels,
        max_additional, bottleneck, per_channel_cost
    """
    specs = _get_server_specs()

    # 현재 실행 중인 작업들의 총 자원 소비
    current_gpu = _RESERVED_GPU_PERCENT
    current_vram = _RESERVED_VRAM_MB
    current_cpu = _RESERVED_CPU_PERCENT

    for job in running_jobs:
        p = _sum_profile(job.get("model_ids", ["object_detection"]))
        current_gpu  += p["gpu_percent"]
        current_vram += p["vram_mb"]
        current_cpu  += p["cpu_percent"]

    # 기본 추천 모델(object_detection) 기준으로 추가 가능 채널 계산
    default_profile = _sum_profile(["object_detection"])
    per_gpu  = default_profile["gpu_percent"]
    per_vram = default_profile["vram_mb"]
    per_cpu  = default_profile["cpu_percent"]

    # 가용 자원
    avail_gpu  = max(0.0, 100.0 - current_gpu)
    avail_vram = max(0.0, (specs["total_vram_mb"] or 0) - current_vram)
    avail_cpu  = max(0.0, 100.0 - current_cpu)

    # 각 자원 기준 추가 가능 채널 수
    by_gpu  = int(avail_gpu  / per_gpu)  if per_gpu  > 0 else 999
    by_vram = int(avail_vram / per_vram) if per_vram > 0 and specs["total_vram_mb"] else 999
    by_cpu  = int(avail_cpu  / per_cpu)  if per_cpu  > 0 else 999

    max_additional = min(by_gpu, by_vram, by_cpu)

    # 병목 자원 판별
    bottleneck = "없음"
    if max_additional == 0:
        mn = min(by_gpu, by_vram, by_cpu)
        if mn == by_vram:
            bottleneck = "VRAM"
        elif mn == by_gpu:
            bottleneck = "GPU"
        else:
            bottleneck = "CPU"
    else:
        mn = min(by_gpu, by_vram, by_cpu)
        if mn == by_vram:
            bottleneck = "VRAM"
        elif mn == by_gpu:
            bottleneck = "GPU"
        else:
            bottleneck = "CPU"

    return {
        "server_specs": specs,
        "model_profiles": MODEL_PROFILES,
        "running_channels": len(running_jobs),
        "max_additional": max_additional,
        "bottleneck": bottleneck,
        "current_usage": {
            "gpu_percent": round(current_gpu, 1),
            "vram_mb": round(current_vram, 1),
            "cpu_percent": round(current_cpu, 1),
        },
        "per_channel_cost": {
            "gpu_percent": per_gpu,
            "vram_mb": per_vram,
            "cpu_percent": per_cpu,
        },
    }
