import httpx

from app.core.config import Settings


def check_ai(settings: Settings) -> dict:
    result = {
        "ollama": "unavailable",
        "model": settings.ollama_model,
        "model_available": False,
    }
    try:
        with httpx.Client(timeout=5) as client:
            response = client.get(f"{settings.ollama_base_url}/api/tags")
            response.raise_for_status()
            names = [item["name"] for item in response.json()["models"]]
        result.update(
            ollama="available", model_available=settings.ollama_model in names
        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        pass
    return result
