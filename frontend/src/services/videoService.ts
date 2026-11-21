import { request } from "./apiClient";
import type { GenerationRequest, PromptExpansion, VideoRecord } from "../types";

export const videoService = {
  list: async () => (await request<{ videos: VideoRecord[] }>("/api/videos")).videos,
  expand: (prompt: string, mode: "idea" | "story", duration: number) =>
    request<PromptExpansion>("/api/prompts/expand", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt, mode, duration }),
    }),
  create: (generation: GenerationRequest) => {
    const data = new FormData();
    data.set("prompt", generation.prompt);
    data.set("source_prompt", generation.source_prompt);
    data.set("prompt_mode", generation.prompt_mode);
    data.set("script_text", generation.script_text);
    data.set("model_id", generation.model_id);
    data.set("negative_prompt", generation.negative_prompt);
    data.set("steps", String(generation.steps));
    data.set("guidance_scale", String(generation.guidance_scale));
    data.set("seed", String(generation.seed));
    data.set("duration", String(generation.duration));
    data.set("aspect_ratio", generation.aspect_ratio);
    data.set("resolution", generation.resolution);
    if (generation.input_file) data.set("input_file", generation.input_file);
    return request<VideoRecord>("/api/videos", { method: "POST", body: data });
  },
  retry: (videoId: string) =>
    request<VideoRecord>(`/api/videos/${encodeURIComponent(videoId)}/retry`, { method: "POST" }),
  cancel: (videoId: string) =>
    request<VideoRecord>(`/api/videos/${encodeURIComponent(videoId)}/cancel`, { method: "POST" }),
  remove: (videoId: string) =>
    request<{ ok: boolean }>(`/api/videos/${encodeURIComponent(videoId)}`, { method: "DELETE" }),
};
