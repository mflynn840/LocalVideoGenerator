import { useEffect, useMemo, useState, type FormEvent } from "react";

import type { GenerationRequest, VideoModel } from "../types";
import { AdvancedSettings } from "./AdvancedSettings";
import { ReferenceUpload } from "./ReferenceUpload";
import { videoService } from "../services/videoService";

interface PromptComposerProps {
  models: VideoModel[];
  busy: boolean;
  onSubmit: (generation: GenerationRequest) => Promise<void>;
}

const initialSettings: Pick<GenerationRequest, "duration" | "resolution" | "steps" | "guidance_scale" | "seed" | "negative_prompt"> = {
  duration: 3,
  resolution: "480p" as const,
  steps: 20,
  guidance_scale: 5,
  seed: -1,
  negative_prompt: "",
};

export function PromptComposer({ models, busy, onSubmit }: PromptComposerProps) {
  const [sourcePrompt, setSourcePrompt] = useState("");
  const [promptMode, setPromptMode] = useState<GenerationRequest["prompt_mode"]>("direct");
  const [modelId, setModelId] = useState("");
  const [aspectRatio, setAspectRatio] = useState<"landscape" | "portrait">("landscape");
  const [inputFile, setInputFile] = useState<File | null>(null);
  const [settings, setSettings] = useState(initialSettings);
  const [error, setError] = useState<string | null>(null);
  const [preparing, setPreparing] = useState(false);
  const availableModels = useMemo(
    () => models.filter((item) => promptMode === "video-edit"
      ? item.task === "video-to-video"
      : item.task !== "video-to-video"),
    [models, promptMode],
  );
  const model = availableModels.find((item) => item.id === modelId);
  const usesScriptWriter = promptMode === "idea" || promptMode === "story";

  useEffect(() => {
    if (availableModels.length && !availableModels.some((item) => item.id === modelId)) {
      setModelId(availableModels.find((item) => item.default)?.id ?? availableModels[0].id);
    }
  }, [availableModels, modelId]);

  useEffect(() => {
    if (model && !model.resolutions.includes(settings.resolution)) {
      setSettings((current) => ({ ...current, resolution: model.resolutions[0] }));
    }
  }, [model, settings.resolution]);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!model || !sourcePrompt.trim()) return;
    setError(null);
    setPreparing(usesScriptWriter);
    try {
      const prepared = promptMode === "idea" || promptMode === "story"
        ? await videoService.expand(sourcePrompt, promptMode, settings.duration)
        : null;
      await onSubmit({
        prompt: prepared?.video_prompt ?? sourcePrompt,
        source_prompt: sourcePrompt,
        prompt_mode: promptMode,
        script_text: prepared?.script ?? "",
        model_id: model.id,
        negative_prompt: settings.negative_prompt,
        steps: settings.steps,
        guidance_scale: settings.guidance_scale,
        seed: settings.seed,
        duration: settings.duration,
        aspect_ratio: aspectRatio,
        resolution: settings.resolution,
        input_file: inputFile,
      });
      setSourcePrompt("");
      setInputFile(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not add this video to the queue.");
    } finally {
      setPreparing(false);
    }
  };

  return (
    <section className="composer panel">
      <div className="section-heading">
        <div><span className="step-tag">01</span><h2>Dream it up</h2></div>
        <span className="local-pill"><i /> PRIVATE &amp; LOCAL</span>
      </div>
      <form onSubmit={submit}>
        <div className="workflow-row">
          <label className="field-label" htmlFor="prompt-mode">Prompt workflow <span>Write directly, use Llama, or remix a clip</span></label>
          <select id="prompt-mode" value={promptMode} onChange={(event) => {
            setPromptMode(event.target.value as GenerationRequest["prompt_mode"]);
            setInputFile(null);
            setError(null);
          }}>
            <option value="direct">Direct video prompt / script</option>
            <option value="idea">Idea → video script · Llama 3.2</option>
            <option value="story">Plot → scene script · Llama 3.2</option>
            <option value="video-edit">Edit an MP4 with text · Wan VACE</option>
          </select>
        </div>
        <label htmlFor="prompt" className="field-label">
          {promptMode === "video-edit"
            ? "Video edit instructions"
            : promptMode === "direct"
              ? "Video prompt or script"
              : promptMode === "idea" ? "Your idea" : "Your plot"}
          <span>{promptMode === "video-edit"
            ? "Describe the visual changes; Wan VACE uses all source frames as a motion reference"
            : usesScriptWriter
              ? "Llama 3.2 will shape this into one short scene"
              : "This text goes straight to the video model"}</span>
        </label>
        <textarea
          id="prompt"
          maxLength={2000}
          placeholder={promptMode === "video-edit"
            ? "Restyle the clip as a hand-painted watercolor animation while preserving the original camera movement and action..."
            : promptMode === "direct"
              ? "A tiny red fox explores a sunlit wildflower meadow, dust motes drifting through golden light, slow cinematic camera movement..."
              : promptMode === "idea"
                ? "A lonely lighthouse keeper discovers a glowing paper boat washed ashore."
                : "A young botanist searches a forgotten greenhouse for a flower that blooms only at night."}
          value={sourcePrompt}
          onChange={(event) => setSourcePrompt(event.target.value)}
          required
        />
        <div className="prompt-footer">
          <span>{promptMode === "video-edit"
            ? "Tip: say what to change and what source motion to keep"
            : usesScriptWriter ? "Keep the concept focused on one visual moment" : "Tip: describe the subject, setting, light & movement"}</span>
          <span>{sourcePrompt.length.toLocaleString()} / 2,000</span>
        </div>
        <div className="field-row">
          <div className="field-block">
            <label className="field-label" htmlFor="model">Model <span>Pick the right creative engine</span></label>
            <select id="model" value={modelId} onChange={(event) => {
              const nextModel = availableModels.find((item) => item.id === event.target.value);
              setModelId(event.target.value);
              if (nextModel && nextModel.task !== model?.task) setInputFile(null);
              if (nextModel && !nextModel.resolutions.includes(settings.resolution)) {
                setSettings((current) => ({ ...current, resolution: nextModel.resolutions[0] ?? "480p" }));
              }
            }} required>
              {availableModels.map((item) => <option key={item.id} value={item.id}>{item.quality_tier.toUpperCase()} · {item.name} · {item.resolution}</option>)}
            </select>
            <p className="model-hint">{model ? `${model.description} · ${model.estimated_vram} VRAM` : "Loading local models…"}</p>
          </div>
          <div className="field-block">
            <label className="field-label" htmlFor="aspect-ratio">Frame <span>Video orientation</span></label>
            <select id="aspect-ratio" value={aspectRatio} onChange={(event) => setAspectRatio(event.target.value as "landscape" | "portrait")}>
              <option value="landscape">Landscape · 16:9</option>
              <option value="portrait">Portrait · 9:16</option>
            </select>
          </div>
        </div>

        {model?.task !== "text-to-video" && model && (
          <ReferenceUpload
            file={inputFile}
            duration={settings.duration}
            videoOnly={model.task === "video-to-video"}
            onChange={setInputFile}
          />
        )}
        <AdvancedSettings value={settings} resolutions={model?.resolutions ?? ["480p"]} fps={model?.fps ?? 16} onChange={setSettings} />
        {error && <div className="form-error" role="alert">{error}</div>}
        <button className="generate-button" type="submit" disabled={busy || preparing || !model || !sourcePrompt.trim() || (model.task !== "text-to-video" && !inputFile)}>
          {preparing ? <><span className="button-spinner" /> Llama is writing your script…</> : busy ? <><span className="button-spinner" /> Adding to your queue…</> : <><span>✦</span> {promptMode === "video-edit" ? "Generate edited video" : usesScriptWriter ? "Write script & generate video" : "Generate video"} <span className="button-arrow">→</span></>}
        </button>
        <p className="generate-note">{promptMode === "video-edit"
          ? `Wan VACE uses up to ${settings.duration} seconds of the MP4 as a motion guide.`
          : usesScriptWriter
            ? "One click: Llama 3.2 writes the scene, then the video model generates it."
            : settings.duration > 5
              ? "Experimental single-pass duration: longer clips use much more memory and can fail on a 16 GB GPU."
              : "Fast defaults: 3 seconds and 20 steps. Runs on your GPU; first-use model setup may take longer."}</p>
      </form>
    </section>
  );
}
