
from google import genai
from google.genai import types

from maintenanceops.core.config import settings


def create_gemini_client() -> genai.Client:
    if not settings.gemini_api_key:
        raise ValueError("GEMINI_API_KEY is not configured")

    return genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(
            timeout=settings.gemini_timeout_ms,
            retry_options=types.HttpRetryOptions(
                attempts=settings.gemini_max_attempts,
                initial_delay=1.0,
                max_delay=4.0,
                exp_base=2.0,
                jitter=1.0,
                http_status_codes=[
                    408,
                    429,
                    500,
                    502,
                    503,
                    504,
                    529,
                ],
            ),
        ),
    )
