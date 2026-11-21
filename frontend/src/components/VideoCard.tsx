import { useEffect, useState } from "react";

import type { VideoModel, VideoRecord } from "../types";

interface VideoCardProps {
  video: VideoRecord;
  models: VideoModel[];
  compact?: boolean;
  onRetry: (id: string) => void;
  onCancel: (id: string) => void;
  onRemove: (id: string) => void;
}

function statusLabel(status: VideoRecord["status"]) {
  if (status === "cancelling") return "Stopping render…";
  if (status === "cancelled") return "Render cancelled";
  if (status === "processing") return "Bringing it to life…";
  if (status === "queued") return "Waiting in the queue…";
  if (status === "failed") return "Needs attention";
  return "Ready to watch";
}

function formatDuration(totalSeconds: number) {
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  if (hours) return `${hours}h ${minutes}m`;
  if (minutes) return `${minutes}m ${seconds}s`;
  return `${seconds}s`;
}

function formatClipLength(totalSeconds: number) {
  return totalSeconds >= 60 ? `${totalSeconds / 60}m` : `${totalSeconds}s`;
}

export function VideoCard({ video, models, compact = false, onRetry, onCancel, onRemove }: VideoCardProps) {
  const [now, setNow] = useState(() => Date.now());
  const modelName = models.find((model) => model.id === video.model_id)?.name ?? video.model_id;
  const canRemove = video.status !== "processing" && video.status !== "cancelling";
  const elapsedSeconds = video.started_at
    ? Math.max(0, Math.floor((now - new Date(video.started_at).getTime()) / 1000))
    : 0;
  const remainingSeconds = video.progress > 0 && video.status === "processing"
    ? Math.max(0, Math.ceil(elapsedSeconds * (100 - video.progress) / video.progress))
    : null;

  useEffect(() => {
    if (video.status !== "processing") return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [video.status]);

  return (
    <article className={`video-card${compact ? " compact-card" : ""}`}>
      {video.status === "completed" && video.media_url ? (
        <video className="video-player" controls preload="metadata" playsInline aria-label={`Generated video: ${video.prompt}`}>
          <source src={video.media_url} type="video/mp4" />
        </video>
      ) : (
        <div className={`video-pending ${video.status}`}>
          <span className="pending-orbit" aria-hidden="true">✳</span>
          <strong>{statusLabel(video.status)}</strong>
          {(video.status === "processing" || video.status === "cancelling") && (
            <div className="render-progress">
              <div className="render-progress-heading">
                <span>{video.status === "cancelling"
                  ? "Stopping after the current step…"
                  : video.progress > 0 ? `Rendering · ${video.progress}%` : "Loading model / starting first step…"}</span>
                <span>{remainingSeconds === null ? `${formatDuration(elapsedSeconds)} elapsed` : `~${formatDuration(remainingSeconds)} left`}</span>
              </div>
              <progress max={100} value={video.progress} aria-label={`Video render progress: ${video.progress}%`} />
              <small>{remainingSeconds === null
                ? "Progress appears after the first denoising step completes; first-use model setup can take longer."
                : "Live estimate from this render's progress"}</small>
            </div>
          )}
          {video.status === "queued" && <small>Waiting for the local GPU…</small>}
          {video.status === "failed" && video.error && <small>{video.error}</small>}
          {video.status === "cancelling" && <small>The current model step must finish before the GPU is released.</small>}
          {video.status === "cancelled" && <small>Cancelled by you. You can queue it again or remove it.</small>}
        </div>
      )}
      <div className="video-meta">
        <p title={video.prompt}>{video.prompt}</p>
        <div className="video-info">
          <span>{modelName} · {video.settings.resolution} · {formatClipLength(video.settings.duration)} · seed {video.settings.seed}</span>
          <span className={`status-text ${video.status}`}>{video.status}</span>
        </div>
        {video.script && <details className="saved-script"><summary>View saved script</summary><p>{video.script}</p></details>}
        <div className="video-actions">
          {video.status === "completed" && video.download_url && (
            <a className="card-action" href={video.download_url} download={`local-video-${video.id}.mp4`}>Download MP4</a>
          )}
          {video.status === "failed" && <button className="card-action" type="button" onClick={() => onRetry(video.id)}>Retry</button>}
          {video.status === "cancelled" && <button className="card-action" type="button" onClick={() => onRetry(video.id)}>Queue again</button>}
          {(video.status === "queued" || video.status === "processing") && (
            <button className="card-action danger-action" type="button" onClick={() => onCancel(video.id)}>Cancel render</button>
          )}
          {video.status === "cancelling" && <button className="card-action" type="button" disabled>Stopping…</button>}
          {canRemove && <button className="card-action danger-action" type="button" onClick={() => onRemove(video.id)}>Remove</button>}
        </div>
      </div>
    </article>
  );
}
