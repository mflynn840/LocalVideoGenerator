import { useEffect, useState } from "react";

import { modelService } from "../services/modelService";
import type { VideoModel } from "../types";

export function useModels(enabled: boolean) {
  const [models, setModels] = useState<VideoModel[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!enabled) {
      setModels([]);
      return;
    }
    let active = true;
    modelService
      .list()
      .then((availableModels) => {
        if (active) {
          setModels(availableModels);
          setError(null);
        }
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Could not load video models.");
      });
    return () => {
      active = false;
    };
  }, [enabled]);

  return { models, error };
}
