import { useEffect, useState } from "react";

interface ReferenceUploadProps {
  file: File | null;
  duration?: number;
  videoOnly?: boolean;
  onChange: (file: File | null) => void;
}

const ACCEPTED_TYPES = new Set([
  "image/jpeg",
  "image/png",
  "image/webp",
  "video/mp4",
  "video/quicktime",
  "video/webm",
]);

export function ReferenceUpload({ file, duration = 5, videoOnly = false, onChange }: ReferenceUploadProps) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!file || !file.type.startsWith("image/")) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const selectFile = (candidate?: File) => {
    if (!candidate) return;
    if (!ACCEPTED_TYPES.has(candidate.type) || (videoOnly && !candidate.type.startsWith("video/"))) {
      onChange(null);
      return;
    }
    onChange(candidate);
  };

  return (
    <div className="reference-block">
      <div className="reference-title">
        <label className="field-label">
          {videoOnly ? "Source video" : "Reference"}
          <span>{videoOnly ? "All frames guide a text-based video edit" : "Image or MP4 video; video generation uses its first frame"}</span>
        </label>
        <span className="optional">{videoOnly ? "REQUIRED FOR VIDEO EDIT" : "REQUIRED FOR I2V"}</span>
      </div>
      <label
        className="drop-zone"
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          selectFile(event.dataTransfer.files[0]);
        }}
      >
        <input
          type="file"
          accept={videoOnly ? "video/mp4,video/quicktime,video/webm" : "image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm"}
          onChange={(event) => selectFile(event.currentTarget.files?.[0])}
        />
        <span className="upload-mark" aria-hidden="true">↑</span>
        <strong>{file?.name ?? "Drop a reference or browse"}</strong>
        <small>{videoOnly
          ? `MP4, MOV or WebM · up to ${duration} seconds used; short clips hold the last frame · 50 MB max`
          : "JPG, PNG, WebP, MP4, MOV or WebM · video up to 30 sec · 50 MB max"}</small>
      </label>
      {file && (
        <button className="remove-reference" type="button" onClick={() => onChange(null)}>
          Remove reference
        </button>
      )}
      {previewUrl && <img className="image-preview" src={previewUrl} alt="Selected image reference" />}
    </div>
  );
}
