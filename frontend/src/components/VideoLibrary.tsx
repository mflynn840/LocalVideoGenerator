import { useMemo, useState } from "react";

import type { VideoModel, VideoRecord, VideoStatus } from "../types";
import { VideoCard } from "./VideoCard";

interface VideoLibraryProps {
  videos: VideoRecord[];
  models: VideoModel[];
  onRetry: (id: string) => void;
  onCancel: (id: string) => void;
  onRemove: (id: string) => void;
}

export function VideoLibrary({ videos, models, onRetry, onCancel, onRemove }: VideoLibraryProps) {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<"all" | VideoStatus>("all");
  const filtered = useMemo(() => videos.filter((video) => {
    const matchesText = `${video.prompt} ${video.model_id}`.toLowerCase().includes(search.trim().toLowerCase());
    return matchesText && (status === "all" || video.status === status);
  }), [search, status, videos]);

  return (
    <section id="library" className="library-section">
      <div className="library-heading">
        <div><div className="eyebrow">YOUR CREATIONS</div><h2>Video library</h2></div>
        <span className="library-status">{videos.length} {videos.length === 1 ? "VIDEO" : "VIDEOS"}</span>
      </div>
      {videos.length > 0 && (
        <div className="library-toolbar">
          <label className="search-field">
            <span aria-hidden="true">⌕</span>
            <input aria-label="Search videos" placeholder="Search prompts or models" value={search} onChange={(event) => setSearch(event.target.value)} />
          </label>
          <select aria-label="Filter videos by status" value={status} onChange={(event) => setStatus(event.target.value as "all" | VideoStatus)}>
            <option value="all">All statuses</option>
            <option value="queued">Queued</option>
            <option value="processing">Processing</option>
            <option value="cancelling">Cancelling</option>
            <option value="cancelled">Cancelled</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
          </select>
        </div>
      )}
      {filtered.length ? (
        <div className="library-grid">
          {filtered.map((video) => <VideoCard key={video.id} video={video} models={models} onRetry={onRetry} onCancel={onCancel} onRemove={onRemove} />)}
        </div>
      ) : (
        <div className="library-empty">{videos.length ? "No videos match those filters." : "Your saved videos will appear here."}</div>
      )}
    </section>
  );
}
