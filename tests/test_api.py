from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.migrations import upgrade_database
from app.models import User, Video


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)

    def override_db():
        with TestingSession() as session:
            yield session

    def init_test_database():
        with TestingSession.begin() as session:
            session.add(User(username="guest", display_name="Guest"))

    app.dependency_overrides[get_db] = override_db
    monkeypatch.setattr("app.main.initialize_database", init_test_database)
    with TestClient(app) as test_client:
        test_client.app.state.test_session_factory = TestingSession
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def guest_client(client):
    response = client.post("/api/login/guest")
    assert response.status_code == 200
    return client


def test_guest_login_and_model_catalog(client):
    assert client.get("/api/models").status_code == 401
    guest_client(client)
    response = client.get("/api/models")
    assert response.status_code == 200
    models = response.json()["models"]
    assert any(model["id"] == "wan-t2v-1.3b" and model["default"] for model in models)
    assert any(model["id"] == "wan-ti2v-5b" and model["quality_tier"] == "medium" for model in models)
    assert any(
        model["id"] == "wan-ti2v-5b-i2v" and model["task"] == "image-to-video"
        for model in models
    )
    assert any(model["id"] == "wan-t2v-14b" and model["quality_tier"] == "good" for model in models)
    assert any(
        model["id"] == "wan-t2v-14b" and model["resolutions"] == ["480p", "720p"]
        for model in models
    )
    assert any(model["id"] == "wan-i2v-14b" and model["task"] == "image-to-video" for model in models)
    assert any(model["id"] == "wan-vace-1.3b" and model["task"] == "video-to-video" for model in models)
    assert any(
        model["id"] == "ltx-video-2.5" and model["task"] == "text-to-video" for model in models
    )
    assert any(model["id"] == "minimax-h3" and model["task"] == "text-to-video" for model in models)


def test_new_text_to_video_models_pass_api_validation(client):
    guest_client(client)
    for model_id in ("ltx-video-2.5", "minimax-h3"):
        response = client.post(
            "/api/videos",
            data={
                "prompt": "A cinematic landscape with gentle movement.",
                "model_id": model_id,
                "duration": "3",
                "resolution": "480p",
            },
        )
        assert response.status_code == 202, response.json()
        video = response.json()
        assert video["model_id"] == model_id
        assert video["prompt_mode"] == "direct"
        assert video["settings"] == {
            "steps": 20,
            "guidance_scale": 5.0,
            "seed": video["settings"]["seed"],
            "duration": 3,
            "num_frames": 73,
            "fps": 24,
            "width": 832,
            "height": 480,
            "aspect_ratio": "landscape",
            "resolution": "480p",
        }


def test_create_text_video_persists_owner_and_settings(client):
    guest_client(client)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "  A paper boat drifting across a quiet blue pond.  ",
            "model_id": "wan-t2v-1.3b",
            "duration": "3",
            "steps": "24",
            "guidance_scale": "4.5",
            "seed": "42",
            "aspect_ratio": "portrait",
            "resolution": "480p",
        },
    )
    assert response.status_code == 202
    video = response.json()
    assert video["status"] == "queued"
    assert video["prompt"] == "A paper boat drifting across a quiet blue pond."
    assert video["settings"] == {
        "steps": 24,
        "guidance_scale": 4.5,
        "seed": 42,
        "duration": 3,
        "num_frames": 49,
        "fps": 16,
        "width": 480,
        "height": 832,
        "aspect_ratio": "portrait",
        "resolution": "480p",
    }
    assert video["progress"] == 0
    assert video["started_at"] is None
    listing = client.get("/api/videos").json()["videos"]
    assert [item["id"] for item in listing] == [video["id"]]
    assert client.get(f"/api/videos/{video['id']}").json()["id"] == video["id"]
    assert video["source_prompt"] == video["prompt"]
    assert video["prompt_mode"] == "direct"


def test_prompt_expansion_uses_local_script_service(client, monkeypatch):
    async def expand(prompt, mode, duration):
        assert prompt == "A lonely lighthouse"
        assert mode == "idea"
        assert duration == 3
        return {
            "title": "The Paper Boat",
            "script": "A keeper finds a glowing boat. The camera slowly pushes in.",
            "video_prompt": "A lighthouse keeper discovers a glowing paper boat in the rain.",
        }

    guest_client(client)
    monkeypatch.setattr("app.api.expand_video_script", expand)
    response = client.post(
        "/api/prompts/expand",
        json={"prompt": "A lonely lighthouse", "mode": "idea", "duration": 3},
    )
    assert response.status_code == 200
    assert response.json()["title"] == "The Paper Boat"
    assert response.json()["video_prompt"].startswith("A lighthouse keeper")


def test_prepared_story_is_saved_with_its_source_and_script(client):
    guest_client(client)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "A lighthouse keeper discovers a glowing paper boat in the rain.",
            "source_prompt": "A lonely lighthouse",
            "prompt_mode": "idea",
            "script_text": "The keeper finds the boat. A slow camera push reveals a warm glow.",
            "model_id": "wan-t2v-1.3b",
        },
    )
    assert response.status_code == 202
    video = response.json()
    assert video["prompt_mode"] == "idea"
    assert video["source_prompt"] == "A lonely lighthouse"
    assert video["script"].startswith("The keeper finds the boat")


def test_720p_video_settings_are_persisted(client):
    guest_client(client)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "A bird glides above a bright coastline.",
            "model_id": "wan-t2v-1.3b",
            "resolution": "720p",
            "duration": "3",
        },
    )
    assert response.status_code == 202
    settings = response.json()["settings"]
    assert settings == {
        "steps": 20,
        "guidance_scale": 5.0,
        "seed": settings["seed"],
        "duration": 3,
        "num_frames": 49,
        "fps": 16,
        "width": 1280,
        "height": 720,
        "aspect_ratio": "landscape",
        "resolution": "720p",
    }


@pytest.mark.parametrize(
    ("duration", "expected_frames"),
    [(8, 129), (10, 161), (20, 321), (30, 481), (60, 961), (120, 1921), (180, 2881), (300, 4801)],
)
def test_long_single_pass_durations_are_persisted(client, duration, expected_frames):
    guest_client(client)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "A bright paper kite drifts over a calm meadow.",
            "model_id": "wan-t2v-1.3b",
            "duration": str(duration),
            "steps": "10",
        },
    )
    assert response.status_code == 202
    settings = response.json()["settings"]
    assert settings["duration"] == duration
    assert settings["num_frames"] == expected_frames


def test_multiple_video_requests_are_queued_independently(client):
    guest_client(client)
    created = [
        client.post(
            "/api/videos",
            data={"prompt": prompt, "model_id": "wan-t2v-1.3b", "duration": "3"},
        ).json()
        for prompt in ("A kite above a hill.", "A boat crossing a lake.")
    ]

    assert all(video["status"] == "queued" for video in created)
    queued_ids = {
        video["id"]
        for video in client.get("/api/videos").json()["videos"]
        if video["status"] == "queued"
    }
    assert {video["id"] for video in created} <= queued_ids


def test_queued_video_can_be_cancelled_and_requeued(client):
    guest_client(client)
    created = client.post(
        "/api/videos",
        data={"prompt": "A kite in a quiet sky.", "model_id": "wan-t2v-1.3b"},
    ).json()

    cancelled = client.post(f"/api/videos/{created['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    queued_again = client.post(f"/api/videos/{created['id']}/retry")
    assert queued_again.status_code == 200
    assert queued_again.json()["status"] == "queued"


def test_processing_video_enters_cancelling_state(client):
    guest_client(client)
    created = client.post(
        "/api/videos",
        data={"prompt": "A kite in a quiet sky.", "model_id": "wan-t2v-1.3b"},
    ).json()
    with client.app.state.test_session_factory.begin() as session:
        session.get(Video, created["id"]).status = "processing"

    response = client.post(f"/api/videos/{created['id']}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "cancelling"
    assert client.delete(f"/api/videos/{created['id']}").status_code == 409


def test_worker_stops_at_next_progress_callback_when_cancelled(client, monkeypatch, tmp_path):
    from app.config import settings
    from app.worker import run_job

    guest_client(client)
    created = client.post(
        "/api/videos",
        data={"prompt": "A kite in a quiet sky.", "model_id": "wan-t2v-1.3b"},
    ).json()
    with client.app.state.test_session_factory.begin() as session:
        session.get(Video, created["id"]).status = "processing"
    monkeypatch.setattr("app.worker.SessionLocal", client.app.state.test_session_factory)
    monkeypatch.setattr("app.worker.settings", replace(settings, media_dir=tmp_path))

    def cancel_during_render(job, output_path, on_progress):
        output_path.write_bytes(b"partial render")
        with client.app.state.test_session_factory.begin() as session:
            session.get(Video, job["id"]).status = "cancelling"
        on_progress(10)

    monkeypatch.setattr("app.generation.generate_video", cancel_during_render)
    run_job({"id": created["id"], "model_id": "wan-t2v-1.3b"})

    with client.app.state.test_session_factory() as session:
        cancelled = session.get(Video, created["id"])
        assert cancelled.status == "cancelled"
        assert cancelled.error_message is None
    assert not (tmp_path / "outputs" / f"{created['id']}.mp4").exists()


def test_mp4_reference_can_be_queued_with_image_to_video_model(client, monkeypatch):
    async def accept_video_reference(upload):
        return "inputs/reference.mp4", "video"

    guest_client(client)
    monkeypatch.setattr("app.api.store_input", accept_video_reference)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "A cinematic continuation of the reference scene.",
            "model_id": "wan-i2v-14b-720p",
            "resolution": "720p",
        },
        files={"input_file": ("reference.mp4", b"video data", "video/mp4")},
    )
    assert response.status_code == 202
    assert response.json()["input_type"] == "video"
    assert response.json()["settings"]["resolution"] == "720p"


def test_ti2v_5b_supports_image_to_video_at_model_native_size_and_fps(client, monkeypatch):
    async def accept_image_reference(_upload):
        return "inputs/reference.png", "image"

    guest_client(client)
    monkeypatch.setattr("app.api.store_input", accept_image_reference)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "A cinematic animation of the subject.",
            "model_id": "wan-ti2v-5b-i2v",
            "resolution": "720p",
        },
        files={"input_file": ("reference.png", b"image data", "image/png")},
    )

    assert response.status_code == 202
    settings = response.json()["settings"]
    assert settings["fps"] == 24
    assert settings["num_frames"] == 73
    assert (settings["width"], settings["height"]) == (1280, 704)


def test_ti2v_5b_supports_text_to_video_at_model_native_size_and_fps(client):
    guest_client(client)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "A cinematic landscape with gentle movement.",
            "model_id": "wan-ti2v-5b",
            "resolution": "720p",
        },
    )

    assert response.status_code == 202
    settings = response.json()["settings"]
    assert settings["fps"] == 24
    assert settings["num_frames"] == 73
    assert (settings["width"], settings["height"]) == (1280, 704)


def test_video_edit_requires_a_video_reference(client):
    guest_client(client)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "Make the clip look like watercolor animation.",
            "prompt_mode": "video-edit",
            "model_id": "wan-vace-1.3b",
        },
    )
    assert response.status_code == 422
    assert "source clip" in response.json()["detail"]


def test_video_edit_mode_requires_vace_model(client):
    guest_client(client)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "Make the clip look like watercolor animation.",
            "prompt_mode": "video-edit",
            "model_id": "wan-t2v-1.3b",
        },
    )
    assert response.status_code == 422
    assert "Wan VACE" in response.json()["detail"]


def test_video_edit_queues_prompt_and_mp4_with_vace(client, monkeypatch):
    async def accept_video_reference(upload):
        assert upload.content_type == "video/mp4"
        return "inputs/reference.mp4", "video"

    guest_client(client)
    monkeypatch.setattr("app.api.store_input", accept_video_reference)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "Turn this scene into a paper-cut animation.",
            "source_prompt": "Turn this scene into a paper-cut animation.",
            "prompt_mode": "video-edit",
            "model_id": "wan-vace-1.3b",
            "duration": "3",
        },
        files={"input_file": ("reference.mp4", b"video data", "video/mp4")},
    )
    assert response.status_code == 202
    video = response.json()
    assert video["model_id"] == "wan-vace-1.3b"
    assert video["prompt_mode"] == "video-edit"
    assert video["input_type"] == "video"
    assert video["settings"]["num_frames"] == 49


def test_video_edit_rejects_image_reference_before_storing_it(client, monkeypatch):
    async def fail_if_stored(_upload):
        pytest.fail("Image input must be rejected before it is stored.")

    guest_client(client)
    monkeypatch.setattr("app.api.store_input", fail_if_stored)
    response = client.post(
        "/api/videos",
        data={
            "prompt": "Turn this scene into a paper-cut animation.",
            "prompt_mode": "video-edit",
            "model_id": "wan-vace-1.3b",
        },
        files={"input_file": ("reference.png", b"image data", "image/png")},
    )
    assert response.status_code == 415
    assert "source clip" in response.json()["detail"]


def test_completed_video_has_inline_viewer_and_mp4_download(client, monkeypatch, tmp_path):
    from app.config import settings

    guest_client(client)
    monkeypatch.setattr("app.api.settings", replace(settings, media_dir=tmp_path))
    video = client.post(
        "/api/videos",
        data={"prompt": "A red kite crosses a blue sky.", "model_id": "wan-t2v-1.3b"},
    ).json()
    media_path = tmp_path / "outputs" / f"{video['id']}.mp4"
    media_path.parent.mkdir(parents=True)
    media_path.write_bytes(b"mp4 test bytes")
    with client.app.state.test_session_factory.begin() as session:
        record = session.get(Video, video["id"])
        record.status = "completed"
        record.output_path = f"outputs/{video['id']}.mp4"

    library_record = client.get("/api/videos").json()["videos"][0]
    assert library_record["media_url"] == f"/api/videos/{video['id']}/media"
    assert library_record["download_url"] == f"/api/videos/{video['id']}/download"
    viewer = client.get(library_record["media_url"])
    assert viewer.status_code == 200
    assert viewer.headers["content-type"] == "video/mp4"
    assert "attachment" not in viewer.headers.get("content-disposition", "")
    assert viewer.content == b"mp4 test bytes"
    download = client.get(library_record["download_url"])
    assert download.status_code == 200
    assert download.headers["content-type"] == "video/mp4"
    assert f'filename="local-video-{video["id"]}.mp4"' in download.headers["content-disposition"]
    assert download.content == b"mp4 test bytes"


def test_failed_video_can_be_retried_and_removed(client):
    guest_client(client)
    created = client.post(
        "/api/videos",
        data={"prompt": "A kite in a quiet sky", "model_id": "wan-t2v-1.3b"},
    ).json()
    with client.app.state.test_session_factory.begin() as session:
        video = session.get(Video, created["id"])
        video.status = "failed"
        video.error_message = "CUDA out of memory"
    retried = client.post(f"/api/videos/{created['id']}/retry")
    assert retried.status_code == 200
    assert retried.json()["status"] == "queued"
    assert retried.json()["error"] is None
    removed = client.delete(f"/api/videos/{created['id']}")
    assert removed.status_code == 200
    assert client.get(f"/api/videos/{created['id']}").status_code == 404


@pytest.mark.parametrize(
    ("data", "expected_detail"),
    [
        ({"prompt": "A forest", "model_id": "not-a-model"}, "Unknown video model"),
        ({"prompt": "A forest", "model_id": "wan-i2v-14b"}, "Add an image or short video reference"),
        ({"prompt": "A forest", "model_id": "wan-i2v-14b", "resolution": "720p"}, "supports these resolutions: 480p"),
        ({"prompt": "Edit this clip", "model_id": "wan-vace-1.3b", "prompt_mode": "video-edit", "resolution": "720p"}, "supports these resolutions: 480p"),
        ({"prompt": "  ", "model_id": "wan-t2v-1.3b"}, "Write a prompt"),
        ({"prompt": "A forest", "model_id": "wan-t2v-1.3b", "duration": "4"}, "Choose a supported duration"),
    ],
)
def test_invalid_generation_requests_are_rejected(client, data, expected_detail):
    guest_client(client)
    response = client.post("/api/videos", data=data)
    assert response.status_code == 422
    assert expected_detail in response.json()["detail"]


def test_video_records_are_not_available_without_session(client):
    guest_client(client)
    created = client.post(
        "/api/videos",
        data={"prompt": "A kite in a quiet sky", "model_id": "wan-t2v-1.3b"},
    ).json()
    client.post("/api/logout")
    assert client.get(f"/api/videos/{created['id']}").status_code == 401


def test_api_health_check(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_schema_upgrade_adds_prompt_workflow_columns():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE videos (id VARCHAR(36) PRIMARY KEY)"))
    upgrade_database(engine)
    columns = {column["name"] for column in inspect(engine).get_columns("videos")}
    assert {"source_prompt", "prompt_mode", "script_text", "progress"} <= columns
    engine.dispose()
