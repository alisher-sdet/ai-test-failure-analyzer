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


def print_report(test_name: str, error_text: str, dom_text: str) -> None:
    result = analyze_test_failure(test_name, error_text, dom_text)
    print("=== AI ОТЧЁТ О ПАДЕНИИ ТЕСТА ===")
    print(f"Тест:         {test_name}")
    print(f"Модель/режим: {result.analyzed_by}")
    print(f"Категория:    {result.category.value} (уверенность: {result.confidence}%)")
    print(f"Flaky-тест:   {'Да' if result.is_flaky_candidate else 'Нет'}")
    print(f"Причина:      {result.root_cause}")
    print(f"Что делать:   {result.suggested_fix}")
    print("-" * 50)


def main() -> None:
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
    parser.add_argument(
        "--dir",
        type=Path,
        help="Директория с артефактами для пакетного анализа (*.log + *.html/*.xml)",
    )
    args = parser.parse_args()

    # Режим 1: Пакетный анализ всей папки (находит все *.log и парные им *.html / *.xml)
    if args.dir and args.dir.is_dir():
        log_files = sorted(args.dir.rglob("*.log"))
        if not log_files:
            print(f"[INFO] В директории '{args.dir}' не найдено файлов *.log.")
            return

        for log_file in log_files:
            test_name = log_file.stem
            error_text = log_file.read_text(encoding="utf-8")

            # Ищем парный файл вёрстки с тем же именем (например, test_loan_apply.html или .xml)
            dom_text = ""
            for ext in (".html", ".xml"):
                candidate_dom = log_file.with_suffix(ext)
                if candidate_dom.exists():
                    dom_text = candidate_dom.read_text(encoding="utf-8")
                    break

            print_report(test_name, error_text, dom_text)
        return

    # Режим 2: Одиночный запуск (по конкретному файлу --log или на встроенном примере)
    error_text = (
        args.log.read_text(encoding="utf-8")
        if args.log and args.log.exists()
        else SAMPLE_ERROR
    )
    dom_text = (
        args.dom.read_text(encoding="utf-8")
        if args.dom and args.dom.exists()
        else ("" if args.log else SAMPLE_DOM)
    )
    print_report(args.test, error_text, dom_text)


if __name__ == "__main__":
    main()
