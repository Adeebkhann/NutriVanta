"""Model provider interface. The only provider shipped is a local Ollama server, so no API key is needed."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Protocol


class ProviderUnavailable(Exception):
    """The model is not configured or cannot be reached."""


class ProviderError(Exception):
    """The model answered with something unusable."""


class Provider(Protocol):
    name: str
    model: str | None

    def status(self) -> tuple[bool, str]: ...

    def generate(self, system: str, user: str, schema: dict) -> dict: ...


class NoProvider:
    name = "none"
    model = None

    def status(self) -> tuple[bool, str]:
        return False, "No model is configured."

    def generate(self, system: str, user: str, schema: dict) -> dict:
        raise ProviderUnavailable(self.status()[1])


class OllamaProvider:
    name = "ollama"

    def __init__(self, url: str, model: str, timeout: float = 180.0):
        self.url, self.model, self.timeout = url.rstrip("/"), model, timeout

    def _call(self, path: str, payload: dict | None, timeout: float) -> dict:
        data = None if payload is None else json.dumps(payload).encode()
        request = urllib.request.Request(self.url + path, data=data, headers={"Content-Type": "application/json"})
        # No proxy: questions must not be routed through a system proxy on the way to a local model.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            reason = "The configured language model is not installed." if error.code == 404 else "The language model returned an error."
            raise ProviderUnavailable(reason) from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise ProviderUnavailable("The language model is not reachable.") from error
        except json.JSONDecodeError as error:
            raise ProviderError("The language model sent an unreadable reply.") from error

    def status(self) -> tuple[bool, str]:
        try:
            names = [m.get("name") for m in self._call("/api/tags", None, 5).get("models", [])]
        except (ProviderUnavailable, ProviderError):
            return False, "Ollama is not running."
        if self.model not in names:
            return False, f"Model {self.model} is not installed (run: ollama pull {self.model})."
        return True, "Ready"

    def generate(self, system: str, user: str, schema: dict) -> dict:
        reply = self._call("/api/chat", {
            "model": self.model,
            "stream": False,
            "format": schema,
            "options": {"temperature": 0, "seed": 7, "num_ctx": 8192, "num_predict": 1200},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }, self.timeout)
        try:
            return json.loads(reply["message"]["content"])
        except (KeyError, TypeError, json.JSONDecodeError) as error:
            raise ProviderError("The language model did not return the expected structure.") from error


def provider_from_env() -> Provider:
    if os.environ.get("NUTRIVANTA_LLM_PROVIDER", "ollama").lower() != "ollama":
        return NoProvider()
    return OllamaProvider(
        os.environ.get("NUTRIVANTA_OLLAMA_URL", "http://127.0.0.1:11434"),
        os.environ.get("NUTRIVANTA_MODEL", "qwen2.5:7b"),
    )
