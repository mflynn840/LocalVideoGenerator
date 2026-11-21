import json

import httpx
from fastapi import HTTPException

from app.config import settings


def _system_prompt(mode: str, duration: int) -> str:
    workflow = "a broad creative idea" if mode == "idea" else "a plot or story summary"
    return (
        "You are a concise screenplay writer for a local text-to-video generator. "
        f"Turn {workflow} into one visually coherent {duration}-second video scene. "
        "Do not add dialogue, title cards, subtitles, or sound instructions. "
        "Keep the action physically plausible and possible to depict in one continuous shot. "
        "Return only a JSON object with three string fields: title (short), script "
        "(a compact screenplay-style description with scene, action, camera, and light), "
        "and video_prompt (a polished natural-language prompt for a diffusion video model). "
        "The video_prompt should be vivid and specific, but not contain instructions about model settings."
    )


async def expand_video_script(prompt: str, mode: str, duration: int) -> dict[str, str]:
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(120), trust_env=False) as client:
            response = await client.post(
                f"{settings.ollama_url}/api/chat",
                json={
                    "model": settings.ollama_model,
                    "messages": [
                        {"role": "system", "content": _system_prompt(mode, duration)},
                        {"role": "user", "content": prompt},
                    ],
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0.65},
                },
            )
    except httpx.ConnectError as exc:
        raise HTTPException(
            503,
            "The local Ollama service is not available. Start the stack and ensure its Llama model is installed.",
        ) from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(504, "The local script writer took too long. Try a shorter idea or plot.") from exc

    if response.status_code == 404:
        raise HTTPException(
            503,
            f"Ollama model '{settings.ollama_model}' is missing. Run ./start.sh to install it.",
        )
    if response.is_error:
        raise HTTPException(502, f"Ollama could not prepare the script (HTTP {response.status_code}).")
    try:
        content = response.json()["message"]["content"]
        result = json.loads(content)
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(502, "Ollama returned an invalid script response. Try again.") from exc

    fields = ("title", "script", "video_prompt")
    if any(not isinstance(result.get(field), str) or not result[field].strip() for field in fields):
        raise HTTPException(502, "Ollama returned an incomplete script. Try again.")
    if len(result["title"]) > 200 or len(result["script"]) > 5000 or len(result["video_prompt"]) > 2000:
        raise HTTPException(502, "Ollama returned a script that is too long. Try a more focused idea.")
    return {field: result[field].strip() for field in fields}
