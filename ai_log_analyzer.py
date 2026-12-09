import os
from enum import Enum
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from openai import OpenAI
from google import genai
from google.genai import types
from dlp_sanitizer import sanitize_payload

load_dotenv()  # Автоматически подгружает переменные из файла .env, если он есть


# 1. Строгая схема ответа (защита от "воды" и галлюцинаций)
class FailureCategory(str, Enum):
    PRODUCT_BUG = "PRODUCT_BUG"          # Реальный баг в приложении / 500 ошибка API
    LOCATOR_CHANGED = "LOCATOR_CHANGED"  # Изменилась вёрстка или ID элемента
    INFRA_TIMEOUT = "INFRA_TIMEOUT"      # Проблема сети, стенда или эмулятора
    TEST_DATA_ISSUE = "TEST_DATA_ISSUE"  # Невалидные или протухшие тестовые данные


class FailureAnalysis(BaseModel):
    category: FailureCategory = Field(description="Категория причины падения теста")
    confidence: int = Field(description="Уверенность в диагнозе от 1 до 100")
    root_cause: str = Field(
        description="Краткое техническое объяснение причины с обязательным указанием точного имени упавшего локатора, URL или кода ошибки из лога (1-2 предложения)"
    )
    suggested_fix: str = Field(
        description="Конкретное действие для QA или разработчика"
    )
    is_flaky_candidate: bool = Field(
        description="Похоже ли падение на нестабильный (flaky) тест"
    )
    analyzed_by: str = Field(default="", description="Имя модели или режима анализа")


# 2. Централизованная DLP-маскировка чувствительных данных (Pre-LLM Gate)
def sanitize_logs(raw_log: str, max_len: int = 4000) -> str:
    cleaned = sanitize_payload(raw_log)
    return cleaned[-max_len:]


# 3. Основная функция анализа (поддержка Demo, Strict Local Zero-Egress, Google Gemini SDK и OpenAI)
def analyze_test_failure(
    test_name: str,
    raw_error_log: str,
    dom_snippet: str = "",
    strict_local: bool | None = None,
) -> FailureAnalysis:
    clean_log = sanitize_logs(raw_error_log)
    clean_dom = sanitize_logs(dom_snippet, max_len=8000)

    if strict_local is None:
        strict_local = os.getenv("AI_ALLOW_CLOUD", "false").lower() != "true"

    def _fallback_report(mode_label: str) -> FailureAnalysis:
        log_lower = clean_log.lower()

        if any(err in log_lower for err in ["500", "502", "503", "internal server error"]):
            return FailureAnalysis(
                category=FailureCategory.PRODUCT_BUG,
                confidence=85,
                root_cause="Сервер вернул критическую ошибку 5xx при обработке запроса.",
                suggested_fix="Проверить логи бэкенд-сервиса и завести баг-репорт на команду разработки.",
                is_flaky_candidate=False,
                analyzed_by=mode_label,
            )
        if any(err in log_lower for err in ["econnrefused", "connectionerror", "network", "dns"]):
            return FailureAnalysis(
                category=FailureCategory.INFRA_TIMEOUT,
                confidence=85,
                root_cause="Сбой сетевого соединения или недоступность тестового стенда / БД.",
                suggested_fix="Проверить доступность окружения и перезапустить упавший джоб в CI.",
                is_flaky_candidate=True,
                analyzed_by=mode_label,
            )
        if any(err in log_lower for err in ["401", "403", "unauthorized", "forbidden", "invalid credentials"]):
            return FailureAnalysis(
                category=FailureCategory.TEST_DATA_ISSUE,
                confidence=80,
                root_cause="Ошибка авторизации или доступа при использовании тестовых учётных данных.",
                suggested_fix="Проверить актуальность токена, пароля и прав тестового пользователя.",
                is_flaky_candidate=False,
                analyzed_by=mode_label,
            )

        return FailureAnalysis(
            category=FailureCategory.LOCATOR_CHANGED,
            confidence=80,
            root_cause="Элемент не найден или не стал кликабельным за отведённое время (Timeout / NoSuchElement).",
            suggested_fix="Сверить селектор в Page Object с актуальным DOM-деревом или проверить время рендера страницы.",
            is_flaky_candidate=True,
            analyzed_by=mode_label,
        )

    # Режим 1: Автоматический демо-режим для CI/CD без платных API-ключей
    if os.getenv("DEMO_MODE", "").lower() == "true":
        return _fallback_report("ci-demo-mode (offline)")

    prompt = f"""
Ты — Senior SDET. Проанализируй падение автотеста и определи точную корневую причину.
Правила выбора category:
- LOCATOR_CHANGED: если в логе TimeoutError/NoSuchElement, либо findElements вернул пустой массив [] при проверке элементов экрана, или в DOM изменился id, class, xpath, data-testid.
- PRODUCT_BUG: если сервер вернул 500/400 ошибку или неверные данные.
- INFRA_TIMEOUT: если упала сеть, база или стенд недоступен.
- TEST_DATA_ISSUE: если не подошли логин/пароль или тестовый аккаунт заблокирован.
Поле confidence заполни числом от 70 до 99.

Имя теста: {test_name}
Стектрейс и лог ошибки:
{clean_log}

Фрагмент DOM / ответа API (если есть):
{clean_dom}
"""

    # Режим 2: Strict Local / Zero-Egress Mode (банковский контур — только локальная Ollama, без облака)
    if strict_local:
        local_base_url = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
        local_model = os.getenv("LLM_MODEL", "qwen2.5-coder:latest")
        if "localhost" not in local_base_url and "127.0.0.1" not in local_base_url:
            raise ValueError(
                f"[SECURITY VIOLATION] AI_STRICT_LOCAL=true запрещает внешний эндпоинт: {local_base_url}"
            )
        try:
            local_client = OpenAI(api_key="ollama", base_url=local_base_url)
            local_res = local_client.beta.chat.completions.parse(
                model=local_model,
                messages=[
                    {"role": "system", "content": "Отвечай кратко, технически точно, на русском языке."},
                    {"role": "user", "content": prompt},
                ],
                response_format=FailureAnalysis,
                temperature=0.1,
            )
            result = local_res.choices[0].message.parsed
            result.analyzed_by = f"Ollama Local Zero-Egress ({local_model})"
            return result
        except Exception:
            return _fallback_report("rule-based-fallback (Zero-Egress offline)")

    # Режим 3: Google Gemini через официальный SDK (поддерживает ключи AQ. и AIza)
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    openai_key = os.getenv("OPENAI_API_KEY", "")
    if gemini_key or openai_key.startswith(("AQ.", "AIza")):
        model_name = os.getenv("LLM_MODEL", "gemini-3.0-flash")
        try:
            gemini_client = genai.Client(
                api_key=gemini_key or openai_key,
                http_options=types.HttpOptions(timeout=15000),
            )
            response = gemini_client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction="Отвечай кратко, технически точно, на русском языке.",
                    response_mime_type="application/json",
                    response_schema=FailureAnalysis,
                    temperature=0.1,
                ),
            )
            result = response.parsed
            result.analyzed_by = f"Google GenAI ({model_name})"
            return result
        except Exception as e:
            print(f"[WARN] Cloud Gemini API временно недоступен ({e}), пробую локальную Ollama...\n")
            try:
                local_client = OpenAI(api_key="ollama", base_url="http://localhost:11434/v1")
                local_res = local_client.beta.chat.completions.parse(
                    model="qwen2.5-coder:latest",
                    messages=[
                        {"role": "system", "content": "Отвечай кратко, технически точно, на русском языке."},
                        {"role": "user", "content": prompt},
                    ],
                    response_format=FailureAnalysis,
                    temperature=0.1,
                )
                result = local_res.choices[0].message.parsed
                result.analyzed_by = "Ollama Local fallback (qwen2.5-coder:latest)"
                return result
            except Exception:
                return _fallback_report("rule-based-fallback (Cloud & Local unavailable)")

    # Режим 4: OpenAI API или локальная Ollama по LLM_BASE_URL
    model_name = os.getenv("LLM_MODEL", "gpt-4o-mini")
    base_url = os.getenv("LLM_BASE_URL", "https://openai.com")
    client = OpenAI(api_key=openai_key or "ollama", base_url=base_url)

    response = client.beta.chat.completions.parse(
        model=model_name,
        messages=[
            {"role": "system", "content": "Отвечай кратко, технически точно, на русском языке."},
            {"role": "user", "content": prompt},
        ],
        response_format=FailureAnalysis,
        temperature=0.1,
    )

    result = response.choices[0].message.parsed
    provider = "Ollama Local" if ("localhost" in base_url or "127.0.0.1" in base_url) else "OpenAI"
    result.analyzed_by = f"{provider} ({model_name})"
    return result
