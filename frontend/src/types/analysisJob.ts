export interface AnalysisJob {
  id: number;
  video_source_id: number;
  name: string;
  status: string;
  selected_models?: string | null;
  recommended_models?: string | null;
  created_at: string;
  started_at?: string | null;
  stopped_at?: string | null;
}