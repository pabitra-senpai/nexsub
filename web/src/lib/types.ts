export type JobStatus = "queued" | "processing" | "done" | "error";

export interface Segment {
  id: number | null;
  start: number;
  end: number;
  text: string;
}

export interface Job {
  id: string;
  status: JobStatus;
  progress: number;
  message: string;
  created_at: number;
  started_at: number | null;
  finished_at: number | null;
  elapsed: number;
  eta: number | null;
  segments: Segment[];
  files: Record<string, string>;
  file_sizes: Record<string, number>;
  language: string | null;
  duration: number | null;
  error: string | null;
  options: Record<string, unknown>;
}

export interface ServerInfo {
  version: string;
  models: string[];
  formats: string[];
  device: string;
  compute_type: string;
  cuda_devices: number;
  runtime: string;
  ffmpeg: boolean;
  default_model: string;
  default_device: string;
  max_upload_mb: number;
  workers: number;
}

export interface JobEvent {
  type: "snapshot" | "status" | "progress" | "segment" | "done" | "error";
  status?: JobStatus;
  progress?: number;
  message?: string;
  segment?: Segment;
  segments?: Segment[];
  files?: Record<string, string>;
  file_sizes?: Record<string, number>;
  language?: string | null;
  duration?: number | null;
  error?: string;
}

export interface JobOptions {
  model: string;
  language: string;
  task: "transcribe" | "translate";
  translate_to: string;
  vad_filter: boolean;
  initial_prompt: string;
  formats: string[];
  burn: boolean;
  font_size: string;
  output_dir: string;
}

export interface HistoryEntry {
  id: string;
  filename: string;
  createdAt: number;
  status: JobStatus;
  language: string | null;
  cues: number;
}
