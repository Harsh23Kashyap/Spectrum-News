import os
from pathlib import Path

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parent

ENV_FILE_BY_APP_ENV = {
    "dev": "variables.dev.env",
    "development": "variables.dev.env",
    "local": "variables.dev.env",
    "test": "variables.dev.env",
    "prod": "variables.prod.env",
    "production": "variables.prod.env",
    "legacy": "variables.env",
}


def resolve_env_file():
    """
    Resolve active env file by priority:
    1) NEWSNERD_ENV_FILE (absolute or backend-relative path)
    2) APP_ENV mapping (dev/prod/legacy)
    3) variables.env fallback
    """
    explicit_env_file = str(os.getenv("NEWSNERD_ENV_FILE", "")).strip()
    if explicit_env_file:
        explicit_path = Path(explicit_env_file)
        if not explicit_path.is_absolute():
            explicit_path = BACKEND_DIR / explicit_path
        return explicit_path

    app_env = str(os.getenv("APP_ENV", "legacy")).strip().lower()
    env_name = ENV_FILE_BY_APP_ENV.get(app_env, "variables.env")
    candidate = BACKEND_DIR / env_name
    if candidate.exists():
        return candidate

    return BACKEND_DIR / "variables.env"


def load_app_env(override=True):
    """
    Load the selected env file and expose its path for diagnostics/UI.
    """
    env_path = resolve_env_file()
    if env_path.exists():
        load_dotenv(env_path, override=override)
    os.environ["NEWSNERD_ACTIVE_ENV_FILE"] = str(env_path)
    return str(env_path)


def get_active_env_file():
    return os.getenv("NEWSNERD_ACTIVE_ENV_FILE") or str(resolve_env_file())
