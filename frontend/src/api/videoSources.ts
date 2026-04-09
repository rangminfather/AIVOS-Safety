import { apiGet, apiPost, apiPatch, apiDelete } from "./client";
import type { VideoSource } from "../types/videoSource";

export function getVideoSources() {
  return apiGet<VideoSource[]>("/video-sources/");
}

export function createVideoSource(payload: {
  name: string;
  source_type: string;
  rtsp_url?: string | null;
  file_path?: string | null;
  description?: string | null;
}) {
  return apiPost<VideoSource>("/video-sources/", payload);
}

export function setCalibration(sourceId: number, referencePx: number, referenceM: number) {
  return apiPatch<VideoSource>(`/video-sources/${sourceId}/calibration`, {
    reference_px: referencePx,
    reference_m: referenceM,
  });
}

export function clearCalibration(sourceId: number) {
  return apiDelete(`/video-sources/${sourceId}/calibration`);
}