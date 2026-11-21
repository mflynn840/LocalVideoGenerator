export interface SessionUser {
  id: number;
  username: string;
  display_name: string;
}

export interface VideoModel {
  id: string;
  name: string;
  task: "text-to-video" | "image-to-video";
  description: string;
  resolution: string;
  resolutions: VideoResolution[];
  estimated_vram: string;
  default: boolean;
}

export type VideoResolution = "480p" | "720p";

export type VideoStatus = "queued" | "processing" | "completed" | "failed";

export interface VideoSettings {
  steps: number;
  guidance_scale: number;
  seed: number;
  duration: number;
  num_frames: number;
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
  prompt_mode: "direct" | "idea" | "story";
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
  prompt_mode: "direct" | "idea" | "story";
  script_text: string;
  model_id: string;
  negative_prompt: string;
  steps: number;
  guidance_scale: number;
  seed: number;
  duration: number;
  aspect_ratio: "landscape" | "portrait";
  resolution: VideoResolution;
  input_file: File | null;
}

export interface PromptExpansion {
  title: string;
  script: string;
  video_prompt: string;
}
