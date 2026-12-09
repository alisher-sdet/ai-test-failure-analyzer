import argparse
from pathlib import Path
from ai_log_analyzer import analyze_test_failure
from dlp_sanitizer import sanitize_payload

SAMPLE_ERROR = """
Test: test_transfer_money_between_cards
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.secretpayload123.sig123
Card: 8600 3800 1234 5678
playwright._impl._errors.TimeoutError: Locator.click: Timeout 10000ms exceeded.
Call log:
  - waiting for locator("[data-testid='submit-transfer-btn']")
"""

SAMPLE_DOM = """
<div class="transfer-footer">
    <button id="btn-confirm-payment" class="btn-primary">Подтвердить перевод</button>
</div>
"""


def print_report(test_name: str, error_text: str, dom_text: str, allow_cloud: bool = False) -> None:
    result = analyze_test_failure(test_name, error_text, dom_text, strict_local=False if allow_cloud else True)
    safe_root_cause = sanitize_payload(result.root_cause)
    safe_suggested_fix = sanitize_payload(result.suggested_fix)

    print("=== AI ОТЧЁТ О ПАДЕНИИ ТЕСТА ===")
    print(f"Тест:         {test_name}")
    print(f"Модель/режим: {result.analyzed_by}")
    print(f"Категория:    {result.category.value} (уверенность: {result.confidence}%)")
    print(f"Flaky-тест:   {'Да' if result.is_flaky_candidate else 'Нет'}")
    print(f"Причина:      {safe_root_cause}")
    print(f"Что делать:   {safe_suggested_fix}")
    print("-" * 50)


def main() -> None:
    parser = argparse.ArgumentParser(description="AI CI/CD Test Failure Triage CLI")
    parser.add_argument("--test", default="test_transfer_money_between_cards", help="Имя упавшего теста")
    parser.add_argument("--log", type=Path, help="Путь к файлу со стектрейсом/логом ошибки")
    parser.add_argument("--dom", type=Path, help="Путь к файлу с DOM (HTML/XML) или ответом API")
    parser.add_argument("--dir", type=Path, help="Директория с артефактами для пакетного анализа (*.log + *.html/*.xml)")
    parser.add_argument(
        "--allow-cloud",
        action="store_true",
        help="Разрешить отправку DLP-очищенных логов в облачные LLM API (Gemini/OpenAI); по умолчанию включён строгий Zero-Egress",
    )
    args = parser.parse_args()

    if args.dir and args.dir.is_dir():
        log_files = sorted(args.dir.rglob("*.log"))
        if not log_files:
            print(f"[INFO] В директории '{args.dir}' не найдено файлов *.log.")
            return

        for log_file in log_files:
            test_name = log_file.stem
            error_text = log_file.read_text(encoding="utf-8")

            dom_text = ""
            for ext in (".html", ".xml"):
                candidate_dom = log_file.with_suffix(ext)
                if candidate_dom.exists():
                    dom_text = candidate_dom.read_text(encoding="utf-8")
                    break

            print_report(test_name, error_text, dom_text, allow_cloud=args.allow_cloud)
        return

    error_text = args.log.read_text(encoding="utf-8") if args.log and args.log.exists() else SAMPLE_ERROR
    dom_text = (
        args.dom.read_text(encoding="utf-8")
        if args.dom and args.dom.exists()
        else ("" if args.log else SAMPLE_DOM)
    )
    print_report(args.test, error_text, dom_text, allow_cloud=args.allow_cloud)


if __name__ == "__main__":
    main()
