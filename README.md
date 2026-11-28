# AI Test Failure Analyzer (CI/CD Triage Assistant)

![Python](https://shields.io)
![Pydantic](https://shields.io)
![Security](https://shields.io)
![CI](https://shields.io)

Инструмент для автоматической первичной диагностики (triage) упавших UI и API автотестов в CI/CD пайплайнах с использованием LLM. Разработан с учётом требований информационной безопасности (финтех/банкинг): встроенная очистка чувствительных данных и поддержка локальных моделей.

## Решаемая проблема

При поддержке больших наборов E2E и мобильных тестов (Playwright, WebdriverIO, Appium) значительная часть времени QA-инженера уходит на ручной разбор ночных прогонов в CI. Данный инструмент перехватывает стектрейс и фрагмент DOM/ответа API при падении теста и классифицирует сбой:

- `PRODUCT_BUG` — ошибка бизнес-логики или сбой бэкенда (5xx).
- `LOCATOR_CHANGED` — изменение вёрстки или атрибутов элементов в UI.
- `INFRA_TIMEOUT` — сетевые задержки, нестабильность тестового стенда или эмулятора.
- `TEST_DATA_ISSUE` — невалидные или устаревшие тестовые данные.

## Ключевые особенности

1. **PII & Secrets Masking (Безопасность данных):** перед отправкой логов во внешний API регулярные выражения автоматически маскируют Bearer/JWT-токены, номера банковских карт и email-адреса.
2. **Строгий формат ответа (Structured Outputs):** использование `Pydantic` гарантирует предсказуемый JSON-ответ с оценкой уверенности (`confidence`) и флагом потенциального `flaky`-теста.
3. **Гибкость подключения (Cloud / On-Premise):** благодаря совместимости с OpenAI SDK инструмент работает как с облачными моделями (`gpt-4o-mini`), так и с полностью локальными LLM в закрытом контуре через **Ollama** (`qwen2.5-coder`, `llama3`).
4. **Интеграция в CI/CD:** готовый workflow для GitHub Actions выводит результат анализа в `Job Summary` сразу после завершения прогона.

## Структура проекта

```text
├── .github/workflows/
│   └── ci.yml               # Пайплайн запуска и публикации AI-отчёта
├── tests/
│   └── test_sanitizer.py    # Unit-тесты проверки маскирования персональных данных
├── ai_log_analyzer.py       # Основной модуль анализа и санитайзер логов
├── requirements.txt         # Зависимости (openai, pydantic, pytest)
└── README.md
```

## Быстрый старт

### 1. Установка

```bash
git clone https://github.com
cd ai-test-failure-analyzer
pip install -r requirements.txt
```

### 2. Запуск с локальной моделью (Ollama — без передачи данных в сеть)

```bash
export LLM_BASE_URL="http://localhost:11434/v1"
export LLM_MODEL="qwen2.5-coder"
python ai_log_analyzer.py
```

### 3. Запуск с OpenAI API

```bash
export OPENAI_API_KEY="sk-..."
export LLM_MODEL="gpt-4o-mini"
python ai_log_analyzer.py
```

## Пример вывода в консоли и CI

```text
=== AI ОТЧЁТ О ПАДЕНИИ ТЕСТА ===
Категория:   LOCATOR_CHANGED (уверенность: 95%)
Flaky-тест:  Нет
Причина:     Тест ожидает элемент с атрибутом data-testid='submit-transfer-btn', однако в актуальном DOM-фрагменте кнопка имеет id='btn-confirm-payment'.
Что делать:  Обновить локатор кнопки подтверждения перевода в Page Object или вернуть атрибут data-testid во фронтенде.
```
