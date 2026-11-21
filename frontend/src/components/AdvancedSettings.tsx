import type { GenerationRequest, VideoDuration, VideoResolution } from "../types";

type Settings = Pick<GenerationRequest, "duration" | "resolution" | "steps" | "guidance_scale" | "seed" | "negative_prompt">;

interface AdvancedSettingsProps {
  value: Settings;
  resolutions: VideoResolution[];
  fps: number;
  onChange: (next: Settings) => void;
}

const durationOptions: { value: VideoDuration; label: string }[] = [
  { value: 3, label: "~3 seconds" },
  { value: 5, label: "~5 seconds" },
  { value: 8, label: "~8 seconds" },
  { value: 10, label: "~10 seconds" },
  { value: 20, label: "~20 seconds · experimental" },
  { value: 30, label: "~30 seconds · experimental" },
  { value: 60, label: "~1 minute · experimental" },
  { value: 120, label: "~2 minutes · experimental" },
  { value: 180, label: "~3 minutes · experimental" },
  { value: 300, label: "~5 minutes · experimental" },
];

export function AdvancedSettings({ value, resolutions, fps, onChange }: AdvancedSettingsProps) {
  const update = <K extends keyof Settings>(key: K, next: Settings[K]) => {
    onChange({ ...value, [key]: next });
  };

  return (
    <details className="advanced-settings">
      <summary><span>Fine-tune your video</span><span className="advanced-label">ADVANCED</span></summary>
      <div className="field-row advanced-row">
        <div className="field-block">
          <label className="field-label" htmlFor="resolution">Resolution <span>Higher detail takes longer</span></label>
          <select id="resolution" value={value.resolution} onChange={(event) => update("resolution", event.target.value as VideoResolution)}>
            {resolutions.map((resolution) => <option key={resolution} value={resolution}>{resolution}</option>)}
          </select>
        </div>
        <div className="field-block">
          <label className="field-label" htmlFor="duration">Duration</label>
          <select id="duration" value={value.duration} onChange={(event) => {
            const selected = durationOptions.find((option) => String(option.value) === event.target.value);
            if (selected) update("duration", selected.value);
          }}>
            {durationOptions.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
          {value.duration > 5 && (
            <p className="model-hint" role="note">
              {value.duration >= 120
                ? `This single-pass render needs ${((value.duration * fps) + 1).toLocaleString()} frames at ${fps} fps; it is exceptionally demanding and likely to run out of memory or take hours on a 16 GB GPU.`
                : "Single-pass long renders are experimental and may take a long time or fail with CUDA out of memory, especially on 16 GB GPUs."}
            </p>
          )}
        </div>
        <div className="field-block">
          <label className="field-label" htmlFor="steps">Quality steps <span>More detail, slower</span></label>
          <input id="steps" type="number" min={10} max={50} value={value.steps} onChange={(event) => update("steps", Number(event.target.value))} />
        </div>
      </div>
      <div className="field-row advanced-row">
        <div className="field-block">
          <label className="field-label" htmlFor="guidance">Prompt strength</label>
          <input id="guidance" type="number" min={1} max={10} step={0.5} value={value.guidance_scale} onChange={(event) => update("guidance_scale", Number(event.target.value))} />
        </div>
        <div className="field-block">
          <label className="field-label" htmlFor="seed">Seed <span>-1 for random</span></label>
          <input id="seed" type="number" min={-1} value={value.seed} onChange={(event) => update("seed", Number(event.target.value))} />
        </div>
      </div>
      <label className="field-label negative-label" htmlFor="negative-prompt">Avoid in your video <span>Optional negative prompt</span></label>
      <input
        id="negative-prompt"
        className="text-input"
        type="text"
        maxLength={1000}
        placeholder="Blurry, low quality, distorted anatomy..."
        value={value.negative_prompt}
        onChange={(event) => update("negative_prompt", event.target.value)}
      />
    </details>
  );
}
