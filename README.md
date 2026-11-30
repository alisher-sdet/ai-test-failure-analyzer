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
4. **Пакетный и одиночный CLI-интерфейс (`cli.py`):** умеет разбирать как отдельные файлы логов и DOM (`--log`, `--dom`), так и целую директорию артефактов CI/CD (`--dir artifacts/`) с автоматическим сопоставлением парных файлов (`*.log` + `*.html`/`*.xml`).
5. **Строгий формат ответа (Structured Outputs):** использование `Pydantic` гарантирует предсказуемый JSON-ответ с оценкой уверенности (`confidence`), именем обработавшей модели и флагом потенциального `flaky`-теста.

## Структура проекта

```text
├── .github/workflows/
│   └── ci.yml               # Пайплайн запуска unit-тестов и пакетного AI-анализа
├── artifacts/               # Примеры логов ошибок и слепков DOM для CI/CD
│   ├── test_loan_apply.html
│   ├── test_loan_apply.log
│   └── test_user_login.log
├── tests/
│   └── test_sanitizer.py    # Unit-тесты маскирования персональных данных и Pydantic-схем
├── ai_log_analyzer.py       # Ядро анализатора: санитайзер, LLM-клиенты и каскадный fallback
├── cli.py                   # CLI-утилита для одиночного и пакетного запуска (--dir / --log / --dom)
├── requirements.txt         # Зависимости (google-genai, openai, pydantic, pytest, python-dotenv)
└── README.md
```

## Быстрый старт

### 1. Установка

```bash
git clone https://github.com/alisher-sdet/ai-test-failure-analyzer
cd ai-test-failure-analyzer
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Варианты запуска CLI

```bash
# Пакетный разбор всех упавших тестов из папки артефактов CI
python cli.py --dir artifacts/

# Одиночный анализ UI-падения (лог + слепок HTML/XML)
python cli.py --test "test_loan_apply" --log artifacts/test_loan_apply.log --dom artifacts/test_loan_apply.html

# Одиночный анализ API-падения (только лог ошибки)
python cli.py --test "test_user_login" --log artifacts/test_user_login.log
```

### 3. Выбор провайдера модели (`.env` или переменные окружения)

**Вариант А: Облачный Google Gemini (через `google-genai` SDK)**

```bash
export GEMINI_API_KEY="ваш_ключ"
export LLM_MODEL="gemini-3.8-flash"
python cli.py --dir artifacts/
```

**Вариант Б: Локальная модель через Ollama (закрытый контур, без выхода в сеть)**

```bash
export GEMINI_API_KEY=""
export LLM_BASE_URL="http://localhost:11434/v1"
export LLM_MODEL="qwen2.5-coder:latest"
python cli.py --dir artifacts/
```

**Вариант В: Оффлайн Rule-Based режим (для CI без API-ключей)**

```bash
export DEMO_MODE="true"
python cli.py --dir artifacts/
```

## Пример вывода в консоли и CI

```text
=== AI ОТЧЁТ О ПАДЕНИИ ТЕСТА ===
Тест:         test_loan_apply
Модель/режим: Ollama Local (qwen2.5-coder:latest)
Категория:    LOCATOR_CHANGED (уверенность: 95%)
Flaky-тест:   Нет
Причина:      Изменение атрибута id кнопки с 'submit-loan-request' на 'btn-send-loan-app'.
Что делать:   Обновите селектор в тесте на 'button[data-testid="btn-send-loan-app"]'.
```
