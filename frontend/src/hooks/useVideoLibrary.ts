import { useCallback, useEffect, useState } from "react";

import { videoService } from "../services/videoService";
import type { GenerationRequest, VideoRecord } from "../types";

export function useVideoLibrary(enabled: boolean) {
  const [videos, setVideos] = useState<VideoRecord[]>([]);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!enabled) return;
    try {
      setVideos(await videoService.list());
      setError(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load your video library.");
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled) {
      setVideos([]);
      return;
    }
    void refresh();
  }, [enabled, refresh]);

  const hasActiveJobs = videos.some((video) => ["queued", "processing", "cancelling"].includes(video.status));
  useEffect(() => {
    if (!enabled || !hasActiveJobs) return;
    const timer = window.setInterval(() => void refresh(), 4000);
    return () => window.clearInterval(timer);
  }, [enabled, hasActiveJobs, refresh]);

  const create = useCallback(
    async (generation: GenerationRequest) => {
      const created = await videoService.create(generation);
      await refresh();
      return created;
    },
    [refresh],
  );
  const retry = useCallback(
    async (videoId: string) => {
      await videoService.retry(videoId);
      await refresh();
    },
    [refresh],
  );
  const cancel = useCallback(
    async (videoId: string) => {
      await videoService.cancel(videoId);
      await refresh();
    },
    [refresh],
  );
  const remove = useCallback(
    async (videoId: string) => {
      await videoService.remove(videoId);
      await refresh();
    },
    [refresh],
  );

  return { videos, error, refresh, create, retry, cancel, remove };
}
