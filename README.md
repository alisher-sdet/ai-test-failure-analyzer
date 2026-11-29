# AI Test Failure Analyzer (CI/CD Triage Assistant)

Инструмент для автоматической первичной диагностики (triage) упавших UI и API автотестов в CI/CD пайплайнах с использованием LLM. Разработан с учётом требований информационной безопасности (финтех/банкинг): встроенная очистка чувствительных данных, поддержка локальных моделей и каскадная отказоустойчивость.

## Решаемая проблема

При поддержке больших наборов E2E и мобильных тестов (Playwright, WebdriverIO, Appium) значительная часть времени QA-инженера уходит на ручной разбор ночных прогонов в CI. Данный инструмент перехватывает стектрейс и фрагмент DOM/ответа API при падении теста и классифицирует сбой:

- `PRODUCT_BUG` — ошибка бизнес-логики или сбой бэкенда (5xx).
- `LOCATOR_CHANGED` — изменение вёрстки или атрибутов элементов в UI.
- `INFRA_TIMEOUT` — сетевые задержки, нестабильность тестового стенда или эмулятора.
- `TEST_DATA_ISSUE` — невалидные или устаревшие тестовые данные.

## Ключевые особенности

1. **PII & Secrets Masking (Безопасность данных):** перед отправкой логов во внешний API регулярные выражения автоматически маскируют Bearer/JWT-токены, номера банковских карт и email-адреса.
2. **Мультипровайдерность (Cloud & On-Premise):** поддержка **Google Gemini** (через официальный `google-genai` SDK), **OpenAI API** и полностью локальных моделей в закрытом контуре через **Ollama** (`qwen2.5-coder`, `gemma3`).
3. **Каскадная отказоустойчивость (Graceful Degradation):** при недоступности облачного API (например, 503/таймаут) анализатор автоматически переключается на локальную модель **Ollama**, а в изолированной CI-среде — на встроенный **Rule-Based (эвристический) парсер** ошибок, не блокируя пайплайн.
4. **Строгий формат ответа (Structured Outputs):** использование `Pydantic` гарантирует предсказуемый JSON-ответ с оценкой уверенности (`confidence`), именем обработавшей модели и флагом потенциального `flaky`-теста.
5. **Интеграция в CI/CD:** готовый workflow для GitHub Actions прогоняет unit-тесты безопасности и выводит результат анализа в `Job Summary`.

## Структура проекта

```text
├── .github/workflows/
│   └── ci.yml               # Пайплайн запуска unit-тестов и публикации AI-отчёта
├── tests/
│   └── test_sanitizer.py    # Unit-тесты маскирования персональных данных и Pydantic-схем
├── ai_log_analyzer.py       # Основной модуль анализа, санитайзер и каскадный fallback
├── requirements.txt         # Зависимости (google-genai, openai, pydantic, pytest, python-dotenv)
└── README.md
```

## Быстрый старт

### 1. Установка

```bash
git clone https://github.com
cd ai-test-failure-analyzer
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Настройка через `.env` или переменные окружения

**Вариант А: Облачный Google Gemini (через `google-genai` SDK)**

```bash
export GEMINI_API_KEY="ваш_ключ"
export LLM_MODEL="gemini-3.8-flash"
python ai_log_analyzer.py
```

**Вариант Б: Локальная модель через Ollama (закрытый контур, без выхода в сеть)**

```bash
export LLM_BASE_URL="http://localhost:11434/v1"
export LLM_MODEL="qwen2.5-coder:latest"
python ai_log_analyzer.py
```

**Вариант В: Оффлайн Rule-Based режим (для CI без API-ключей)**

```bash
export DEMO_MODE="true"
python ai_log_analyzer.py
```

## Пример вывода в консоли и CI

```text
=== AI ОТЧЁТ О ПАДЕНИИ ТЕСТА ===
Модель/режим: Google GenAI (gemini-3.8-flash)
Категория:    LOCATOR_CHANGED (уверенность: 98%)
Flaky-тест:   Нет
Причина:      Элемент с локатором [data-testid='submit-transfer-btn'] не найден в DOM из-за отсутствия атрибута data-testid у кнопки подтверждения перевода. В актуальной верстке кнопка содержит только id='btn-confirm-payment'.
Что делать:   Восстановить атрибут data-testid='submit-transfer-btn' на кнопке в коде компонента или обновить локатор в автотесте на актуальный (#btn-confirm-payment).
```
