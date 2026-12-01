"""Local Ollama transport and application configuration."""
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class UniMateError(Exception):
    """An actionable user-facing application error."""


@dataclass(frozen=True)
class Settings:
    data: Path
    url: str
    model: str
    embedding: str
    timeout: int
    context_length: int = 8192

    @classmethod
    def load(cls):
        try:
            timeout = int(os.getenv("UNIMATE_TIMEOUT", "240"))
            context_length = int(os.getenv("UNIMATE_CONTEXT_LENGTH", "8192"))
        except ValueError as exc:
            raise UniMateError("UNIMATE_TIMEOUT and UNIMATE_CONTEXT_LENGTH must be positive integers.") from exc
        if timeout <= 0:
            raise UniMateError("UNIMATE_TIMEOUT must be a positive number of seconds.")
        if not 8192 <= context_length <= 32768:
            raise UniMateError("UNIMATE_CONTEXT_LENGTH must be between 8192 and 32768.")
        return cls(
            Path(os.getenv("UNIMATE_DATA", ".unimate")),
            os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/"),
            os.getenv("UNIMATE_MODEL", "qwen3.5:4b"),
            os.getenv("UNIMATE_EMBEDDING", "qwen3-embedding:4b"),
            timeout,
            context_length,
        )


class Ollama:
    def __init__(self, settings):
        self.settings = settings

    def request(self, path, payload=None):
        body = None if payload is None else json.dumps(payload).encode()
        req = Request(self.settings.url + path, data=body,
                      headers={"Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=self.settings.timeout) as response:
                result = json.load(response)
            if not isinstance(result, dict) or result.get("error"):
                raise UniMateError(f"Ollama returned an invalid response for {path}.")
            return result
        except HTTPError as exc:
            try:
                raw_error = exc.read(2048).decode("utf-8", errors="replace")
                parsed_error = json.loads(raw_error)
                detail = parsed_error.get("error", "") if isinstance(parsed_error, dict) else ""
            except (OSError, ValueError, AttributeError):
                detail = ""
            if isinstance(detail, str) and any(marker in detail.casefold() for marker in (
                    "context length", "prompt is longer", "input length", "num_ctx")):
                raise UniMateError(
                    "Ollama rejected the request because it exceeded the model context. "
                    "Clear old conversation context, shorten the request, or explicitly increase "
                    "UNIMATE_CONTEXT_LENGTH within its validated range."
                ) from exc
            raise UniMateError(f"Ollama {path} failed (HTTP {exc.code}). Check model availability and context size.") from exc
        except TimeoutError as exc:
            raise UniMateError(
                f"Ollama {path} timed out after {self.settings.timeout} seconds. Retry when the model server is ready."
            ) from exc
        except URLError as exc:
            if isinstance(getattr(exc, "reason", None), TimeoutError):
                raise UniMateError(
                    f"Ollama {path} timed out after {self.settings.timeout} seconds. Retry when the model server is ready."
                ) from exc
            raise UniMateError(f"Ollama {path} is unavailable. Check OLLAMA_URL and the running server.") from exc
        except (OSError, ValueError) as exc:
            raise UniMateError(f"Ollama {path} is unavailable or returned invalid JSON. Check OLLAMA_URL and the running server.") from exc

    def models(self):
        models = self.request("/api/tags").get("models")
        if not isinstance(models, list) or not all(isinstance(m, dict) and isinstance(m.get("name"), str) for m in models):
            raise UniMateError("Ollama returned an invalid model list.")
        return {m["name"] for m in models}

    def chat(self, messages, tools=None):
        payload = {"model": self.settings.model, "messages": messages,
                   "stream": False, "think": False,
                   "options": {"temperature": 0, "num_ctx": self.settings.context_length, "num_predict": 500}}
        if tools:
            payload["tools"] = tools
        # Ollama tokenization is model-specific. This conservative byte estimate
        # reserves output and chat-template space, then fails before an oversized
        # request reaches the model. It is a resource guard, not a token counter.
        request_bytes = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        safe_input_bytes = int((self.settings.context_length - 1012) * 3.5)
        if request_bytes > safe_input_bytes:
            raise UniMateError(
                "The model request exceeds the configured context budget "
                f"({request_bytes} bytes > {safe_input_bytes} safe estimated bytes). "
                "Clear old conversation context, shorten the request, or explicitly increase "
                "UNIMATE_CONTEXT_LENGTH within its validated range."
            )
        msg = self.request("/api/chat", payload).get("message")
        if (not isinstance(msg, dict) or msg.get("role") != "assistant"
                or not isinstance(msg.get("content", ""), str)):
            raise UniMateError("Ollama returned no assistant message.")
        return msg

    def embed(self, texts):
        try:
            values = self.request("/api/embed", {"model": self.settings.embedding,
                                  "input": texts, "truncate": False}).get("embeddings")
        except UniMateError as exc:
            raise UniMateError(
                f"Embedding model {self.settings.embedding} is unavailable or failed: {exc}"
            ) from exc
        if not isinstance(values, list) or len(values) != len(texts):
            raise UniMateError("Incomplete embedding response.")
        result = []
        for vector in values:
            if not isinstance(vector, list) or not vector or not all(isinstance(x, (float, int)) and math.isfinite(x) for x in vector):
                raise UniMateError("Invalid embedding vector.")
            norm = math.sqrt(sum(x*x for x in vector))
            if not norm:
                raise UniMateError("Empty embedding direction.")
            result.append([x / norm for x in vector])
        return result
