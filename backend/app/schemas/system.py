from pydantic import BaseModel


class SystemStatusRead(BaseModel):
    app_name: str
    environment: str
    cpu_percent: float
    memory_percent: float
    gpu_percent: float | None = None
    vram_percent: float | None = None
    temperature: float | None = None