import { request } from "./apiClient";
import type { VideoModel } from "../types";

export const modelService = {
  list: async () => (await request<{ models: VideoModel[] }>("/api/models")).models,
};
