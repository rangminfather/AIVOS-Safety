import { apiGet } from "./client";

export interface SystemStatus {
  app_name: string;
  environment: string;
  cpu_percent: number;
  memory_percent: number;
  gpu_percent?: number | null;
  vram_percent?: number | null;
  temperature?: number | null;
}

export function getSystemStatus() {
  return apiGet<SystemStatus>("/system/status");
}