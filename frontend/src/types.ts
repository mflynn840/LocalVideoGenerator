export interface SessionUser {
  id: number;
  username: string;
  display_name: string;
}

export interface VideoModel {
  id: string;
  name: string;
  task: "text-to-video" | "image-to-video" | "video-to-video";
  description: string;
  resolution: string;
  resolutions: VideoResolution[];
  estimated_vram: string;
  fps: 16 | 24;
  quality_tier: "fast" | "medium" | "good";
  default: boolean;
}

export type VideoResolution = "480p" | "720p";
export type VideoDuration = 3 | 5 | 8 | 10 | 20 | 30 | 60 | 120 | 180 | 300;

export type VideoStatus = "queued" | "processing" | "cancelling" | "cancelled" | "completed" | "failed";

export interface VideoSettings {
  steps: number;
  guidance_scale: number;
  seed: number;
  duration: VideoDuration;
  num_frames: number;
  fps: 16 | 24;
  width: number;
  height: number;
  aspect_ratio: "landscape" | "portrait";
  resolution: VideoResolution;
}

export interface VideoRecord {
  id: string;
  status: VideoStatus;
  prompt: string;
  source_prompt: string | null;
  prompt_mode: "direct" | "idea" | "story" | "video-edit";
  script: string;
  negative_prompt: string;
  model_id: string;
  settings: VideoSettings;
  input_type: "image" | "video" | null;
  created_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  progress: number;
  error: string | null;
  media_url: string | null;
  download_url: string | null;
}

export interface GenerationRequest {
  prompt: string;
  source_prompt: string;
  prompt_mode: "direct" | "idea" | "story" | "video-edit";
  script_text: string;
  model_id: string;
  negative_prompt: string;
  steps: number;
  guidance_scale: number;
  seed: number;
  duration: VideoDuration;
  aspect_ratio: "landscape" | "portrait";
  resolution: VideoResolution;
  input_file: File | null;
}

export interface PromptExpansion {
  title: string;
  script: string;
  video_prompt: string;
}
