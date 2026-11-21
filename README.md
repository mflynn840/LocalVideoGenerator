# Local Video Generator

A private, local-first video studio. Write a direct video prompt, turn a rough idea or story into a short script with local Llama 3.2, choose an open-weight video model, adjust generation settings, and watch the result in your browser. Jobs and generated videos are saved in a persistent local library.

The typed React frontend, FastAPI application, Ollama script writer, and generation worker run in Docker. Video inference uses your NVIDIA GPU through CUDA; the 3B script-writing model runs locally on CPU to avoid competing with diffusion for VRAM. Models, prompts, inputs, and outputs stay in local Docker volumes. The app binds to `127.0.0.1` and has a passwordless guest workspace for development on a trusted machine.

## What it does

- **Text-to-video:** Wan 2.1 T2V 1.3B is the default for 16 GB GPUs and supports 480p and 720p. Its 480p output is generally more stable.
- **Optional large models:** Wan 2.1 T2V 14B and I2V 14B checkpoints support higher-capacity generation. They are downloaded only when selected and use sequential CPU/RAM offload; generation will be much slower.
- **Local script writing:** Llama 3.2 3B through Ollama can turn an idea or plot into a short-scene script and diffusion-ready prompt in the same click that queues video generation. Direct prompt/script mode bypasses the writer.
- **Video references:** upload a short MP4, MOV, or WebM as an image-to-video reference. The worker extracts its first frame; this is reference-frame animation, not full clip-to-clip video transformation.
- Prompt and negative prompt, 3- or 5-second output, landscape or portrait framing, 480p/720p resolution selection, inference steps, prompt guidance, and repeatable/random seed.
- A persistent per-guest queue and searchable, filterable video library, with in-app MP4 playback, explicit MP4 downloads, live render progress/ETA, retry, and delete actions.

The model list is deliberately small and curated. Model licenses and memory needs can change by checkpoint; review each model card and license before use. The models are downloaded from Hugging Face when you install or select them.

Wan 2.2 TI2V 5B is a newer unified text/image model, but its upstream Diffusers instructions currently require a development Diffusers build and at least 24 GB of GPU memory for single-GPU use. This stack targets a 16 GB RTX 5080, so it stays with the supported Wan 2.1 pipelines rather than promising a model that may not fit reliably.

## Requirements

- Linux with Docker Engine and Docker Compose v2.
- NVIDIA GPU, current NVIDIA driver, and NVIDIA Container Toolkit configured for Docker. This project was set up for an RTX 5080 with 16 GB VRAM.
- At least 16 GB system RAM; 32 GB or more is strongly recommended. 64 GB is recommended for the optional 14B models, which offload layer weights from GPU memory into system RAM.
- Internet access and disk space for the first image build and model downloads. The default 1.3B model and Llama 3.2 3B each need multiple GB; the optional 14B model needs substantially more storage.

Docker Desktop / WSL2 users need GPU support enabled and the GPU visible to Docker. The install script checks CUDA from inside the worker container. It does not install Docker, NVIDIA drivers, or the container toolkit.

## Install and start

```sh
./install.sh
./start.sh
```

Installation creates a private `.env` with a randomly generated session signing key, builds the Docker image, checks GPU access, downloads the default video model, and pulls the configured Ollama model (`llama3.2:3b` by default). The first install downloads several GB and can take time; the video and language models are downloaded independently. Then open **http://localhost:8080** and choose **Enter as guest**.

`install.sh` builds the Docker image (including all Python dependencies), checks GPU access, installs the default Wan 2.1 1.3B model into the persistent model volume, and pulls the configured Ollama model. `start.sh` starts the already-installed stack without rebuilding or re-downloading the video model.

```sh
./install.sh                 # Build and install defaults; run again after code updates
./start.sh                   # Start the app in the background
docker compose logs -f app worker
docker compose down          # Stop containers; keep saved videos and models
```

Change `PORT`, `DEFAULT_MODEL`, or `OLLAMA_MODEL` in `.env`, then run `./start.sh`. To install a larger model before selecting it in the UI, use its catalog ID:

```sh
docker compose run --rm model-init python -m app.download_model --model wan-t2v-14b
```

`HF_TOKEN` in `.env` is optional and is only needed if Hugging Face requires authentication for a model repository.

## Use the studio

1. Sign in to the local guest workspace. It has no password by design.
2. Choose a prompt workflow: enter a final prompt/script directly, describe an idea, or outline a plot. One click in idea/plot mode asks Llama 3.2 for a script, then queues video generation.
3. Select a video model. Text-to-video works from a prompt alone; image-to-video accepts an image or a short MP4/MOV/WebM reference.
4. Choose frame orientation and, under **Fine-tune your video**, resolution and generation settings.
5. Generate. The preview and library show step progress and a live, approximate time-remaining estimate once rendering begins.
6. Watch completed MP4s in the app, download them, retry failures, remove items, or search and filter the library. Your clips persist across container restarts.

Prompt preparation makes a single short-scene script rather than a multi-shot film screenplay, because the current diffusion job generates one continuous 3- or 5-second clip. The video reference mode extracts only the first frame from an uploaded clip and uses it like an image prompt; it does not preserve the source video's motion or perform full video-to-video transfer.

## Models and performance

| Role | Model / repository | Task | Guidance |
|---|---|---|---|
| Video · default | `Wan-AI/Wan2.1-T2V-1.3B-Diffusers` | Text-to-video, 480p/720p | Recommended for a 16 GB GPU; 480p is more stable |
| Video · optional | `Wan-AI/Wan2.1-T2V-14B-Diffusers` | Text-to-video, 480p/720p | Sequential CPU offload; 64 GB host RAM recommended |
| Video · optional | `Wan-AI/Wan2.1-I2V-14B-480P-Diffusers` | Image / video-first-frame reference to video, 480p | Sequential CPU offload; slow |
| Video · optional | `Wan-AI/Wan2.1-I2V-14B-720P-Diffusers` | Image / video-first-frame reference to video, 720p | Sequential CPU offload; slow and memory intensive |
| Script writer | Ollama `llama3.2:3b` | Idea/plot to script and diffusion prompt | Runs locally on CPU; configurable with `OLLAMA_MODEL` |

The 1.3B model uses GPU-resident inference when enough VRAM is free and automatically falls back to model CPU offload when memory is tight. The 14B models always use sequential layer offload into system RAM because their weights do not fit in 16 GB of VRAM. Offload trades memory for speed; 14B renders can take a long time. The ETA is calculated from live denoising-step progress and should be treated as an estimate.

The default 1.3B checkpoint is installed by `install.sh`; optional 14B checkpoints are downloaded on first selection. The worker runs one generation at a time to avoid GPU contention. Uploaded videos are validated and only their first frame conditions the output; the app does not preserve source motion or perform full video-to-video transformation.

## Architecture

```text
Browser ── React/Vite ── FastAPI ── SQLite library and queue
                            ├──── Ollama / Llama 3.2 (CPU script writer)
                            └──── GPU worker / Diffusers / CUDA
                                   │
                         persistent model and media volumes
```

```text
frontend/src/
  components/   reusable studio, form, uploader, library, and video cards
  hooks/        session, model catalog, library polling, toast state
  services/     typed HTTP client and session/model/video APIs
  types.ts      shared API and view-model types
app/
  api.py        authenticated endpoints and validation
  catalog.py    video model metadata
  database.py   SQLAlchemy session and SQLite setup
  migrations.py versioned SQLite schema upgrades
  schemas.py    typed request and response DTOs
  prompting.py  local Ollama script generation
  generation.py model loading and diffusion inference
  worker.py     persistent single-GPU job consumer
```

The Vite build is included in the Docker image and served by FastAPI. `compose.yaml` defines the web service, Ollama, one GPU worker, and model storage. Startup checks the Ollama model cache before downloading, so it does not fetch model weights again on each launch.

The app and worker share a local SQLite database and media volume. Run one worker replica; this is a single-machine setup, not a horizontally scaled job service. SQLite is chosen for a compact personal deployment. Schema updates are applied at startup. A multi-user network service should move to a server database and replace passwordless guest access before exposure.

## Security and privacy

- Ports bind to localhost, the containers drop Linux capabilities, and the filesystem is read-only except for temporary files and named data/model volumes.
- Browser sessions use a generated signing secret, HTTP-only signed session cookies, and `SameSite=Lax`. API and video playback require the guest session.
- Uploaded media is size-limited, decoded/validated, stored under generated names, and never served from a public static directory.
- This is a **development-oriented local application**, not a public multi-tenant service. The guest account is intentionally shared, has no password, and anyone with access to the local app can see its library. Do not expose the port to a LAN, reverse proxy, or the internet without adding real authentication, CSRF/origin protection, and deployment hardening.
- Prompt text and generation inputs go to the local model worker. Hugging Face is contacted to download weights; set `HF_HUB_DISABLE_TELEMETRY` remains enabled in the container.
- Ollama is only reachable on the private Compose network. It is not published to the host.

## Development and tests

The production image contains the pinned backend dependencies and builds the frontend with a Node build stage. For local frontend development, run Vite at `http://localhost:5173` while the Docker API is running on port 8080:

```sh
cd frontend
npm ci
npm run dev
```

For local API tests, install `requirements-dev.txt` into a Python environment and run `python -m pytest -q`. Tests cover session requirements, model discovery, prompt expansion, request validation, persisted queue settings, retry/delete behavior, and health; they do not call Ollama or run GPU inference. Check compose configuration with:

```sh
docker compose config -q
```

## Troubleshooting

- **Install says CUDA is unavailable:** confirm `nvidia-smi` works on the host, NVIDIA Container Toolkit is installed, and `docker run --rm --gpus all ... nvidia-smi` works. Restart Docker after configuring GPU support.
- **The app is not ready:** `docker compose ps` and `docker compose logs app worker` show service health and startup errors.
- **Out of GPU/system memory:** use the default 1.3B model, lower inference steps, close other GPU workloads, and ensure the host has adequate RAM. The optional 14B image model is slower because it offloads layers.
- **Model download fails:** check internet access and disk space. If the repository requires credentials, set `HF_TOKEN` in `.env`, then run `./start.sh` again.
- **Script writing is unavailable:** check `docker compose ps ollama` and `docker compose logs ollama`. `./start.sh` ensures the configured `OLLAMA_MODEL` is pulled.
- **Change the default model:** set `DEFAULT_MODEL=wan-t2v-1.3b` or `DEFAULT_MODEL=wan-i2v-14b` in `.env`. The larger model is lazy-downloaded when used.
