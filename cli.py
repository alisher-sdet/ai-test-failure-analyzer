import argparse
from pathlib import Path
from ai_log_analyzer import analyze_test_failure

SAMPLE_ERROR = """
Test: test_transfer_money_between_cards
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.secretpayload
Card: 4276 3800 1234 5678
playwright._impl._errors.TimeoutError: Locator.click: Timeout 10000ms exceeded.
Call log:
  - waiting for locator("[data-testid='submit-transfer-btn']")
"""

SAMPLE_DOM = """
<div class="transfer-footer">
    <button id="btn-confirm-payment" class="btn-primary">Подтвердить перевод</button>
</div>
"""


def main():
    parser = argparse.ArgumentParser(description="AI CI/CD Test Failure Triage CLI")
    parser.add_argument(
        "--test", default="test_transfer_money_between_cards", help="Имя упавшего теста"
    )
    parser.add_argument(
        "--log", type=Path, help="Путь к файлу со стектрейсом/логом ошибки"
    )
    parser.add_argument(
        "--dom", type=Path, help="Путь к файлу с DOM (HTML/XML) или ответом API"
    )
    args = parser.parse_args()

    error_text = (
        args.log.read_text(encoding="utf-8")
        if args.log and args.log.exists()
        else SAMPLE_ERROR
    )
    dom_text = (
        args.dom.read_text(encoding="utf-8")
        if args.dom and args.dom.exists()
        else SAMPLE_DOM
    )

    result = analyze_test_failure(args.test, error_text, dom_text)

    print("=== AI ОТЧЁТ О ПАДЕНИИ ТЕСТА ===")
    print(f"Тест:         {args.test}")
    print(f"Модель/режим: {result.analyzed_by}")
    print(f"Категория:    {result.category.value} (уверенность: {result.confidence}%)")
    print(f"Flaky-тест:   {'Да' if result.is_flaky_candidate else 'Нет'}")
    print(f"Причина:      {result.root_cause}")
    print(f"Что делать:   {result.suggested_fix}")


if __name__ == "__main__":
    main()
