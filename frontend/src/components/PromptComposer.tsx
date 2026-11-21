import { useEffect, useState, type FormEvent } from "react";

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
  duration: 5,
  resolution: "480p" as const,
  steps: 30,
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
  const model = models.find((item) => item.id === modelId);

  useEffect(() => {
    if (models.length && !models.some((item) => item.id === modelId)) {
      setModelId(models.find((item) => item.default)?.id ?? models[0].id);
    }
  }, [models, modelId]);

  useEffect(() => {
    if (model && !model.resolutions.includes(settings.resolution)) {
      setSettings((current) => ({ ...current, resolution: model.resolutions[0] }));
    }
  }, [model, settings.resolution]);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!model || !sourcePrompt.trim()) return;
    setError(null);
    setPreparing(promptMode !== "direct");
    try {
      const prepared = promptMode === "direct"
        ? null
        : await videoService.expand(sourcePrompt, promptMode, settings.duration);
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
          <label className="field-label" htmlFor="prompt-mode">Prompt workflow <span>Write directly or let Llama prepare the script</span></label>
          <select id="prompt-mode" value={promptMode} onChange={(event) => {
            setPromptMode(event.target.value as GenerationRequest["prompt_mode"]);
            setError(null);
          }}>
            <option value="direct">Direct video prompt / script</option>
            <option value="idea">Idea → video script · Llama 3.2</option>
            <option value="story">Plot → scene script · Llama 3.2</option>
          </select>
        </div>
        <label htmlFor="prompt" className="field-label">
          {promptMode === "direct" ? "Video prompt or script" : promptMode === "idea" ? "Your idea" : "Your plot"}
          <span>{promptMode === "direct" ? "This text goes straight to the video model" : "Llama 3.2 will shape this into one short scene"}</span>
        </label>
        <textarea
          id="prompt"
          maxLength={2000}
          placeholder={promptMode === "direct"
            ? "A tiny red fox explores a sunlit wildflower meadow, dust motes drifting through golden light, slow cinematic camera movement..."
            : promptMode === "idea"
              ? "A lonely lighthouse keeper discovers a glowing paper boat washed ashore."
              : "A young botanist searches a forgotten greenhouse for a flower that blooms only at night."}
          value={sourcePrompt}
          onChange={(event) => setSourcePrompt(event.target.value)}
          required
        />
        <div className="prompt-footer">
          <span>{promptMode === "direct" ? "Tip: describe the subject, setting, light & movement" : "Keep the concept focused on one visual moment"}</span>
          <span>{sourcePrompt.length.toLocaleString()} / 2,000</span>
        </div>
        <div className="field-row">
          <div className="field-block">
            <label className="field-label" htmlFor="model">Model <span>Pick the right creative engine</span></label>
            <select id="model" value={modelId} onChange={(event) => {
              const nextModel = models.find((item) => item.id === event.target.value);
              setModelId(event.target.value);
              if (nextModel && !nextModel.resolutions.includes(settings.resolution)) {
                setSettings((current) => ({ ...current, resolution: nextModel.resolutions[0] ?? "480p" }));
              }
            }} required>
              {models.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.resolution}</option>)}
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

        {model?.task === "image-to-video" && <ReferenceUpload file={inputFile} onChange={setInputFile} />}
        <AdvancedSettings value={settings} resolutions={model?.resolutions ?? ["480p"]} onChange={setSettings} />
        {error && <div className="form-error" role="alert">{error}</div>}
        <button className="generate-button" type="submit" disabled={busy || preparing || !model || !sourcePrompt.trim()}>
          {preparing ? <><span className="button-spinner" /> Llama is writing your script…</> : busy ? <><span className="button-spinner" /> Adding to your queue…</> : <><span>✦</span> {promptMode === "direct" ? "Generate video" : "Write script & generate video"} <span className="button-arrow">→</span></>}
        </button>
        <p className="generate-note">{promptMode === "direct" ? "Runs on your GPU. First use of a model downloads weights; generation can take a few minutes." : "One click: Llama 3.2 writes the scene, then the video model generates it."}</p>
      </form>
    </section>
  );
}
