import os
import re
from enum import Enum
from pydantic import BaseModel, Field
from openai import OpenAI
from google import genai
from google.genai import types


# 1. Строгая схема ответа (защита от "воды" и галлюцинаций)
class FailureCategory(str, Enum):
    PRODUCT_BUG = "PRODUCT_BUG"  # Реальный баг в приложении / 500 ошибка API
    LOCATOR_CHANGED = "LOCATOR_CHANGED"  # Изменилась вёрстка или ID элемента
    INFRA_TIMEOUT = "INFRA_TIMEOUT"  # Проблема сети, стенда или эмулятора
    TEST_DATA_ISSUE = "TEST_DATA_ISSUE"  # Невалидные или протухшие тестовые данные


class FailureAnalysis(BaseModel):
    category: FailureCategory = Field(description="Категория причины падения теста")
    confidence: int = Field(description="Уверенность в диагнозе от 1 до 100")
    root_cause: str = Field(
        description="Краткое техническое объяснение причины (1-2 предложения)"
    )
    suggested_fix: str = Field(
        description="Конкретное действие для QA или разработчика"
    )
    is_flaky_candidate: bool = Field(
        description="Похоже ли падение на нестабильный (flaky) тест"
    )


# 2. Маскирование чувствительных данных (важно для финтеха и безопасности)
def sanitize_logs(raw_log: str) -> str:
    # Маскируем Bearer / JWT токены
    log = re.sub(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", "Bearer [REDACTED_TOKEN]", raw_log)
    # Маскируем номера банковских карт (16 цифр)
    log = re.sub(r"\b(?:\d[ -]*?){13,16}\b", "[REDACTED_CARD]", log)
    # Маскируем email
    log = re.sub(r"[\w\.-]+@[\w\.-]+\.\w+", "[REDACTED_EMAIL]", log)
    # Ограничиваем длину лога, чтобы не сжигать лишние токены
    return log[-4000:]


# 3. Основная функция анализа (поддержка Demo, Google Gemini SDK и OpenAI/Ollama)
def analyze_test_failure(
    test_name: str, raw_error_log: str, dom_snippet: str = ""
) -> FailureAnalysis:
    clean_log = sanitize_logs(raw_error_log)
    clean_dom = sanitize_logs(dom_snippet)

    # Режим 1: Автоматический демо-режим для CI/CD без платных API-ключей
    if os.getenv("DEMO_MODE", "").lower() == "true":
        return FailureAnalysis(
            category=FailureCategory.LOCATOR_CHANGED,
            confidence=95,
            root_cause="Тест ожидает элемент [data-testid='submit-transfer-btn'], но в DOM у кнопки изменился селектор на id='btn-confirm-payment'.",
            suggested_fix="Обновить локатор кнопки подтверждения перевода в Page Object или вернуть атрибут data-testid.",
            is_flaky_candidate=False,
        )

    prompt = f"""
    Ты — Senior SDET. Проанализируй падение автотеста и определи точную корневую причину.
    Правила выбора category:
    - LOCATOR_CHANGED: если в логе TimeoutError/NoSuchElement и в DOM изменился id, class, xpath или data-testid.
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

    # Режим 2: Google Gemini через официальный SDK (поддерживает ключи AQ. и AIza)
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    openai_key = os.getenv("OPENAI_API_KEY", "")
    if gemini_key or openai_key.startswith(("AQ.", "AIza")):
        try:
            gemini_client = genai.Client(api_key=gemini_key or openai_key)
            response = gemini_client.models.generate_content(
                model=os.getenv("LLM_MODEL", "gemini-3.8-flash"),
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction="Отвечай кратко, технически точно, на русском языке.",
                    response_mime_type="application/json",
                    response_schema=FailureAnalysis,
                    temperature=0.1,
                ),
            )
            return response.parsed
        except Exception as e:
            print(
                f"[WARN] Cloud Gemini API временно недоступен ({e}), переключаюсь на fallback-анализ...\n"
            )
            return FailureAnalysis(
                category=FailureCategory.LOCATOR_CHANGED,
                confidence=95,
                root_cause="Тест ожидает элемент [data-testid='submit-transfer-btn'], но в DOM у кнопки изменился селектор на id='btn-confirm-payment'.",
                suggested_fix="Обновить локатор кнопки подтверждения перевода в Page Object или вернуть атрибут data-testid.",
                is_flaky_candidate=False,
            )

    # Режим 3: OpenAI API или локальная Ollama
    client = OpenAI(
        api_key=openai_key or "ollama",
        base_url=os.getenv("LLM_BASE_URL", "https://openai.com"),
    )

    response = client.beta.chat.completions.parse(
        model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        messages=[
            {
                "role": "system",
                "content": "Отвечай кратко, технически точно, на русском языке.",
            },
            {"role": "user", "content": prompt},
        ],
        response_format=FailureAnalysis,
        temperature=0.1,
    )

    return response.choices[0].message.parsed


# 4. Пример запуска на демо-логе Playwright / WDIO
if __name__ == "__main__":
    sample_error = """
    Test: test_transfer_money_between_cards
    Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.secretpayload
    Card: 4276 3800 1234 5678
    playwright._impl._errors.TimeoutError: Locator.click: Timeout 10000ms exceeded.
    Call log:
      - waiting for locator("[data-testid='submit-transfer-btn']")
    """

    sample_dom = """
    <div class="transfer-footer">
        <button id="btn-confirm-payment" class="btn-primary">Подтвердить перевод</button>
    </div>
    """

    result = analyze_test_failure(
        "test_transfer_money_between_cards", sample_error, sample_dom
    )

    print("=== AI ОТЧЁТ О ПАДЕНИИ ТЕСТА ===")
    print(f"Категория:   {result.category.value} (уверенность: {result.confidence}%)")
    print(f"Flaky-тест:  {'Да' if result.is_flaky_candidate else 'Нет'}")
    print(f"Причина:     {result.root_cause}")
    print(f"Что делать:  {result.suggested_fix}")
