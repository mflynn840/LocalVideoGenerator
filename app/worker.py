import logging
import signal
import time
from datetime import datetime, timezone

from sqlalchemy import select, update

from app.database import SessionLocal, initialize_database
from app.config import settings
from app.models import Video

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("video-worker")
stopping = False


def stop_worker(_signum, _frame) -> None:
    global stopping
    stopping = True


def claim_job() -> dict | None:
    with SessionLocal.begin() as session:
        job = session.scalar(select(Video).where(Video.status == "queued").order_by(Video.created_at).limit(1))
        if job is None:
            return None
        changed = session.execute(
            update(Video)
            .where(Video.id == job.id, Video.status == "queued")
            .values(status="processing", started_at=datetime.now(timezone.utc), error_message=None, progress=0)
        ).rowcount
        if changed != 1:
            return None
        return {
            "id": job.id,
            "model_id": job.model_id,
            "prompt": job.prompt,
            "negative_prompt": job.negative_prompt,
            "settings_json": job.settings_json,
            "input_path": job.input_path,
            "input_type": job.input_type,
        }


def run_job(job: dict) -> None:
    output_name = f"{job['id']}.mp4"
    output_path = settings.media_dir / "outputs" / output_name
    try:
        from app.generation import GenerationCancelled, generate_video

        output_path.parent.mkdir(parents=True, exist_ok=True)

        def update_progress(progress: int) -> None:
            with SessionLocal.begin() as session:
                video = session.get(Video, job["id"])
                if video is None or video.status != "processing":
                    raise GenerationCancelled
                video.progress = progress

        generate_video(job, output_path, update_progress)
    except GenerationCancelled:
        logger.info("Generation cancelled for job %s", job["id"])
        with SessionLocal.begin() as session:
            session.execute(
                update(Video)
                .where(Video.id == job["id"], Video.status == "cancelling")
                .values(status="cancelled", completed_at=datetime.now(timezone.utc), error_message=None)
            )
        output_path.unlink(missing_ok=True)
        return
    except Exception as exc:
        logger.exception("Generation failed for job %s", job["id"])
        with SessionLocal.begin() as session:
            video = session.get(Video, job["id"])
            if video is not None and video.status == "cancelling":
                video.status = "cancelled"
                video.error_message = None
                video.completed_at = datetime.now(timezone.utc)
            elif video is not None and video.status == "processing":
                video.status = "failed"
                video.error_message = str(exc)[:1000]
                video.completed_at = datetime.now(timezone.utc)
        output_path.unlink(missing_ok=True)
        error_text = str(exc).lower()
        if "cuda" in error_text and "out of memory" in error_text:
            logger.error("Exiting worker after CUDA OOM so Docker can reset its CUDA context.")
            raise SystemExit(1) from exc
        return
    cancelled = False
    with SessionLocal.begin() as session:
        video = session.get(Video, job["id"])
        if video is not None and video.status == "cancelling":
            video.status = "cancelled"
            video.completed_at = datetime.now(timezone.utc)
            cancelled = True
        elif video is not None and video.status == "processing":
            video.status = "completed"
            video.output_path = f"outputs/{output_name}"
            video.error_message = None
            video.completed_at = datetime.now(timezone.utc)
            video.progress = 100
    if cancelled:
        output_path.unlink(missing_ok=True)
        logger.info("Generation cancelled for job %s", job["id"])
        return
    logger.info("Generation completed for job %s", job["id"])


def main() -> None:
    signal.signal(signal.SIGTERM, stop_worker)
    signal.signal(signal.SIGINT, stop_worker)
    initialize_database()
    with SessionLocal.begin() as session:
        session.execute(
            update(Video)
            .where(Video.status == "cancelling")
            .values(status="cancelled", completed_at=datetime.now(timezone.utc), error_message=None)
        )
        session.execute(
            update(Video)
            .where(Video.status == "processing")
            .values(status="queued", started_at=None, error_message=None, progress=0)
        )
    logger.info("Worker ready")
    while not stopping:
        job = claim_job()
        if job is None:
            time.sleep(2)
            continue
        run_job(job)
    logger.info("Worker stopped")


if __name__ == "__main__":
    main()
