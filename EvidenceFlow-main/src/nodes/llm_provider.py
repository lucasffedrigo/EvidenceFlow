import os
import re
import time
from typing import Iterable, Optional


PROVIDER_ALIASES = {
    "gemini": "gemini",
    "google": "gemini",
    "google_genai": "gemini",
    "openai": "openai",
    "chatgpt": "openai",
    "gpt": "openai",
}


def normalize_provider(provider: Optional[str], default: str = "gemini") -> str:
    """Normaliza aliases de provedores usados nas variaveis de ambiente."""
    provider_name = (provider or default).strip().lower()
    normalized = PROVIDER_ALIASES.get(provider_name)
    if not normalized:
        valid = ", ".join(sorted(PROVIDER_ALIASES))
        raise ValueError(f"Provedor de IA invalido: {provider_name}. Use um destes: {valid}")
    return normalized


def _first_env(names: Iterable[str]) -> Optional[str]:
    for name in names:
        value = os.getenv(name)
        if value:
            return value
    return None


def _model_env_names_for_provider(names: Iterable[str], provider: str) -> list[str]:
    ignored_prefix = "OPENAI_" if provider == "gemini" else "GEMINI_"
    return [name for name in names if not name.startswith(ignored_prefix)]


def build_chat_model(
    provider: Optional[str],
    *,
    gemini_api_key: Optional[str] = None,
    openai_api_key: Optional[str] = None,
    temperature: float = 0.1,
    model: Optional[str] = None,
    model_env_names: Optional[Iterable[str]] = None,
    default_gemini_model: str = "gemini-2.5-flash",
    default_openai_model: str = "gpt-4o-mini",
    force_json_output: bool = False,
):
    """Cria um chat model LangChain para Gemini ou OpenAI."""
    normalized_provider = normalize_provider(provider)
    env_names = _model_env_names_for_provider(list(model_env_names or []), normalized_provider)

    if normalized_provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY nao configurada")

        selected_model = model or _first_env(env_names + ["GEMINI_MODEL"]) or default_gemini_model
        return ChatGoogleGenerativeAI(
            model=selected_model,
            google_api_key=api_key,
            temperature=temperature,
        )

    if normalized_provider == "openai":
        from langchain_openai import ChatOpenAI

        api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY nao configurada")

        selected_model = model or _first_env(env_names + ["OPENAI_MODEL"]) or default_openai_model
        model_kwargs = {}
        if force_json_output:
            model_kwargs["response_format"] = {"type": "json_object"}

        return ChatOpenAI(
            model=selected_model,
            openai_api_key=api_key,
            temperature=temperature,
            model_kwargs=model_kwargs,
        )

    raise ValueError(f"Provedor de IA nao suportado: {normalized_provider}")


def configured_for_provider(
    provider: Optional[str],
    *,
    gemini_api_key: Optional[str] = None,
    openai_api_key: Optional[str] = None,
) -> bool:
    normalized_provider = normalize_provider(provider)
    if normalized_provider == "gemini":
        return bool(gemini_api_key or os.getenv("GEMINI_API_KEY"))
    if normalized_provider == "openai":
        return bool(openai_api_key or os.getenv("OPENAI_API_KEY"))
    return False


def invoke_with_retries(llm, messages, *, attempts: int = 4, base_delay: float = 3.0):
    """Invoca o LLM com retry simples para limites temporarios de API."""
    last_error = None

    for attempt in range(1, attempts + 1):
        try:
            return llm.invoke(messages)
        except Exception as error:
            last_error = error
            error_text = str(error)
            normalized_error = error_text.lower()
            is_rate_limit = (
                "429" in normalized_error
                or "rate_limit" in normalized_error
                or "rate limit" in normalized_error
                or "tokens per min" in normalized_error
            )

            if not is_rate_limit or attempt == attempts:
                raise

            wait_seconds = _retry_delay_seconds(error_text, base_delay, attempt)
            print(f"Rate limit da API. Tentando novamente em {wait_seconds:.1f}s...")
            time.sleep(wait_seconds)

    raise last_error


def _retry_delay_seconds(error_text: str, base_delay: float, attempt: int) -> float:
    match = re.search(r"try again in ([0-9]+(?:\.[0-9]+)?)s", error_text, re.IGNORECASE)
    if match:
        return float(match.group(1)) + 1.0

    return base_delay * attempt
