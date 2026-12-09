# AI Test Failure Analyzer (Zero-Egress CI/CD Triage Assistant)

Инструмент для автоматической первичной диагностики (triage) упавших UI, API и мобильных автотестов в CI/CD пайплайнах с использованием LLM. Разработан с учётом строгих банковских требований информационной безопасности (**Fail-Closed / Zero-Egress по умолчанию**, централизованная DLP-маскировка и каскадная отказоустойчивость).

## Решаемая проблема

При поддержке больших наборов E2E и мобильных тестов (WebdriverIO, Appium, Pytest, Playwright) значительная часть времени QA-инженера уходит на ручной разбор ночных прогонов в CI. Данный инструмент перехватывает стектрейс и фрагмент DOM/XML/ответа API при падении теста и классифицирует сбой:

- `PRODUCT_BUG` — ошибка бизнес-логики или сбой бэкенда (5xx).
- `LOCATOR_CHANGED` — изменение вёрстки или атрибутов элементов в UI.
- `INFRA_TIMEOUT` — сетевые задержки, нестабильность тестового стенда или эмулятора.
- `TEST_DATA_ISSUE` — невалидные или устаревшие тестовые данные.

## Ключевые особенности

1. **Zero-Egress by Default (Безопасный дефолт / Fail-Closed):** по умолчанию запрещает обращение к внешним облачным LLM API и работает исключительно через локальный эндпоинт (**Ollama** `http://localhost:11434/v1`). Выход в облако разрешается только при явной передаче флага `--allow-cloud`.
2. **Централизованный Pre-LLM и Post-LLM DLP Gate (`dlp_sanitizer.py`):** регулярные выражения маскируют Bearer/JWT-токены, банковские карты (включая Uzcard `8600` и Humo `9860` с пробелами/дефисами), номера телефонов (`+998`), 14-значный ПИНФЛ, email-адреса, пароли, OTP и CVV как до отправки промпта в модель, так и в итоговом отчёте.
3. **Мультипровайдерность и каскадная отказоустойчивость (Graceful Degradation):** поддержка локальных моделей (**Ollama**: `qwen2.5-coder`, `gemma3`), корпоративных OpenAI-совместимых GPU-серверов, **Google Gemini** (`google-genai` SDK) и встроенного **Rule-Based (эвристического) парсера** ошибок при недоступности LLM.
4. **Пакетный и одиночный CLI-интерфейс (`cli.py`):** разбирает как отдельные файлы логов и DOM/XML (`--log`, `--dom`), так и целую директорию артефактов CI/CD (`--dir artifacts/`) с автоматическим сопоставлением парных файлов (`*.log` + `*.html`/`*.xml`).
5. **Строгий формат ответа (Structured Outputs):** использование `Pydantic` гарантирует предсказуемый формат ответа с оценкой уверенности (`confidence`), именем обработавшей модели/режима и флагом потенциального `flaky`-теста.

## Структура проекта

```text
ai-test-failure-analyzer/
├── .github/workflows/
│   └── ci.yml               # Пайплайн запуска unit-тестов и Zero-Egress AI-анализа
├── artifacts/               # Примеры логов ошибок и слепков DOM для демо-запуска
│   ├── test_loan_apply.html
│   ├── test_loan_apply.log
│   └── test_user_login.log
├── tests/
│   ├── test_sanitizer.py    # Unit-тесты маскирования данных и Pydantic-схем
│   └── test_dlp_sanitizer.py# Unit-тесты банковских DLP-паттернов (Uzcard/Humo, ПИНФЛ, OTP)
├── ai_log_analyzer.py       # Ядро анализатора: LLM-клиенты и каскадный fallback
├── cli.py                   # CLI-утилита для одиночного и пакетного запуска (--dir / --log / --dom)
├── dlp_sanitizer.py         # Централизованный DLP-модуль маскировки чувствительных данных
├── pytest.ini               # Конфигурация Pytest
├── requirements.txt         # Зависимости (google-genai, openai, pydantic, pytest, python-dotenv)
└── README.md
```

## Быстрый старт

### 1. Установка

```bash
git clone https://github.com
cd ai-test-failure-analyzer
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Варианты запуска CLI

```bash
# Режим 1: Строгий Zero-Egress по умолчанию (только локальная Ollama, без выхода в облако)
LLM_MODEL="qwen2.5-coder:latest" python cli.py --dir artifacts/

# Режим 2: Точечный анализ одного падения (лог + слепок HTML/XML)
LLM_MODEL="qwen2.5-coder:latest" python cli.py --test "test_loan_apply" --log artifacts/test_loan_apply.log --dom artifacts/test_loan_apply.html

# Режим 3: Облачный Google Gemini / OpenAI (требует явного флага --allow-cloud)
GEMINI_API_KEY="ваш_ключ" LLM_MODEL="gemini-3.0-flash" python cli.py --allow-cloud --dir artifacts/

# Режим 4: Мгновенный оффлайн Rule-Based режим (для CI без запущенной LLM)
DEMO_MODE="true" python cli.py --dir artifacts/
```

## Пример вывода в консоли и CI

```text
=== AI ОТЧЁТ О ПАДЕНИИ ТЕСТА ===
Тест:         test_loan_apply
Модель/режим: Ollama Local Zero-Egress (qwen2.5-coder:latest)
Категория:    LOCATOR_CHANGED (уверенность: 95%)
Flaky-тест:   Нет
Причина:      Изменение атрибута id кнопки с 'submit-loan-request' на 'btn-send-loan-app'.
Что делать:   Обновите селектор в тесте на 'button[data-testid="btn-send-loan-app"]'.
```
