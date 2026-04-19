import os
from pathlib import Path
from typing import Any

import toml


class Config:
    def __init__(self) -> None:
        self._config: dict[str, Any] = {}
        self._config_path = self._get_config_path()
        self._load()

    def _get_config_path(self) -> Path:
        xdg_config = os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")
        config_dir = Path(xdg_config) / "httphive"
        config_dir.mkdir(parents=True, exist_ok=True)
        return config_dir / "config.toml"

    def _load(self) -> None:
        if self._config_path.exists():
            self._config = toml.load(self._config_path)
        else:
            self._config = self._get_default_config()
            self._save()

    def _get_default_config(self) -> dict[str, Any]:
        return {
            "default": {
                "server_url": "https://api.httphive.io",
                "database_path": str(Path.home() / ".config" / "httphive" / "httphive.db"),
                "api_key": "",
            }
        }

    def _save(self) -> None:
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._config_path, "w") as f:
            toml.dump(self._config, f)

    def get(self, key: str, section: str = "default") -> Any:
        return self._config.get(section, {}).get(key)

    @property
    def server_url(self) -> str:
        env_url = os.environ.get("HTTPHIVE_SERVER_URL")
        if env_url:
            return env_url
        return self.get("server_url", "default") or "https://api.httphive.io"

    @property
    def database_path(self) -> str:
        env_path = os.environ.get("HTTPHIVE_DATABASE_PATH")
        if env_path:
            return env_path
        default_path = str(Path.home() / ".config" / "httphive" / "httphive.db")
        return self.get("database_path", "default") or default_path

    @property
    def api_key(self) -> str:
        env_key = os.environ.get("API_KEY")
        if env_key:
            return env_key
        return self.get("api_key", "default") or ""


config = Config()