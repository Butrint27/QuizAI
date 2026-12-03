"""Model-specific transport options stay here; never in assessment services."""

import httpx

from app.core.config import Settings
from app.modules.ai.prompts import build_prompt, system_prompt
from app.modules.ai.wire import decode_response, output_schema


class OllamaFailure(RuntimeError):
    """Contains only a fixed safe failure code, never upstream body or prompt."""


class OllamaClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.capabilities: dict[str, set[str]] = {}
        self.client = httpx.Client(
            base_url=settings.ollama_base_url,
            timeout=httpx.Timeout(
                read=settings.ollama_timeout_seconds,
                connect=settings.ollama_connect_timeout_seconds,
                write=10,
                pool=5,
            ),
        )

    def close(self):
        self.client.close()

    def model_capabilities(self, model: str) -> set[str]:
        if model not in self.capabilities:
            response = self.client.post("/api/show", json={"model": model}, timeout=5)
            response.raise_for_status()
            details = response.json()
            if not isinstance(details, dict) or not isinstance(
                details.get("capabilities", []), list
            ):
                raise ValueError("Invalid model metadata.")
            self.capabilities[model] = set(details.get("capabilities", []))
        return self.capabilities[model]

    def warm_up(self, model: str):
        """Bounded cold-load allowance separate from prompt/inference timeout."""
        try:
            loaded = self.client.get("/api/ps", timeout=5)
            loaded.raise_for_status()
            loaded_data = loaded.json()
            if (
                not isinstance(loaded_data, dict)
                or not isinstance(loaded_data.get("models", []), list)
                or any(
                    not isinstance(item, dict) for item in loaded_data.get("models", [])
                )
            ):
                raise ValueError("Invalid loaded-model metadata.")
            if any(
                item.get("name") == model
                and item.get("context_length", 0) >= self.settings.ollama_context_size
                for item in loaded_data.get("models", [])
            ):
                return
            response = self.client.post(
                "/api/generate",
                json={
                    "model": model,
                    "stream": False,
                    "keep_alive": f"{self.settings.ollama_keep_alive_seconds}s",
                    "options": {
                        "num_ctx": self.settings.ollama_context_size,
                        "num_thread": self.settings.ollama_num_threads,
                    },
                },
                timeout=httpx.Timeout(
                    read=self.settings.ollama_load_timeout_seconds,
                    connect=self.settings.ollama_connect_timeout_seconds,
                    write=10,
                    pool=5,
                ),
            )
            response.raise_for_status()
            load_result = response.json()
            if not isinstance(load_result, dict) or load_result.get("done") is not True:
                raise OllamaFailure("model_load_failed")
        except httpx.TimeoutException:
            raise OllamaFailure("model_load_timeout") from None
        except (httpx.HTTPError, ValueError, TypeError):
            raise OllamaFailure("model_load_failed") from None

    def generate(self, configuration: dict, count: int, existing: list[str]) -> str:
        try:
            model = configuration.get("model", self.settings.ollama_model)
            capabilities = self.model_capabilities(model)
            body = {
                "model": model,
                "system": system_prompt(configuration),
                "prompt": build_prompt(configuration, count, existing),
                "format": output_schema(
                    count,
                    len(configuration["scope"]),
                    configuration.get("language_code"),
                    configuration.get("difficulty"),
                ),
                "stream": False,
                "keep_alive": f"{self.settings.ollama_keep_alive_seconds}s",
                "options": {
                    "temperature": 0.4,
                    "num_predict": self.settings.ollama_output_token_limit,
                    "num_ctx": self.settings.ollama_context_size,
                    "num_thread": self.settings.ollama_num_threads,
                },
            }
            if "thinking" in capabilities:
                body["think"] = self.settings.ollama_think
            response = self.client.post("/api/generate", json=body)
            response.raise_for_status()
            result = response.json()
            if not isinstance(result, dict):
                raise TypeError("Invalid completion envelope.")
            if (
                result.get("done") is not True
                or result.get("done_reason") == "length"
                or not isinstance(result.get("response"), str)
                or not result["response"].strip()
            ):
                raise OllamaFailure("incomplete_model_response")
            return decode_response(result["response"], configuration, count)
        except httpx.TimeoutException:
            raise OllamaFailure("ollama_timeout") from None
        except httpx.HTTPStatusError as error:
            code = (
                "model_unavailable"
                if error.response.status_code == 404
                else "ollama_http_failure"
            )
            raise OllamaFailure(code) from None
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            raise OllamaFailure("invalid_or_unavailable_model_response") from None
