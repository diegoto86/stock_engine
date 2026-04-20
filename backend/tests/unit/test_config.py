from pathlib import Path

from app.core import config


def test_env_file_resolves_to_repo_root() -> None:
    expected = Path(__file__).resolve().parents[3] / ".env"

    assert config.REPO_ROOT == expected.parent
    assert config.ENV_FILE == expected
    assert config.Settings.model_config["env_file"] == expected
