export interface VideoSource {
  id: number;
  name: string;
  source_type: string;
  rtsp_url?: string | null;
  file_path?: string | null;
  description?: string | null;
  is_active: boolean;
  created_at: string;
  px_per_meter?: number | null;
}