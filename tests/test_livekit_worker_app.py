import pytest

from src.livekit_backend import worker_app


def test_validate_required_env_accepts_complete_local_config(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "openai-key")

    worker_app._validate_required_env(["OPENAI_API_KEY"])


def test_validate_required_env_rejects_missing_values(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with pytest.raises(SystemExit, match="OPENAI_API_KEY"):
        worker_app._validate_required_env(["OPENAI_API_KEY"])


def test_worker_main_runs_local_dry_run_without_processing_tts(monkeypatch) -> None:
    monkeypatch.setattr(
        worker_app,
        "parse_args",
        lambda: type(
            "Args",
            (),
            {
                "scenario_id": "SCN_0001",
                "customer_id": None,
                "participant_label": "voice_worker",
                "worker_mode": "local_dry_run",
                "idle_seconds": 0.01,
                "transcript": "",
            },
        )(),
    )

    exit_code = worker_app.main()

    assert exit_code == 0


def test_validate_runtime_env_requires_openai_only_for_transcript_mode(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    args = type("Args", (), {"transcript": "Xin chao"})()

    with pytest.raises(SystemExit, match="OPENAI_API_KEY"):
        worker_app._validate_runtime_env(args)
