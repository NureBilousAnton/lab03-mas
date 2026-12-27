# lab03-mas

Команда агентів для рев'ю коду Rust на Google ADK: три рецензенти працюють паралельно, головний рецензент складає звіт, критик його перевіряє.

    cd review-team
    cp .env.example .env              # додати ключ Gemini API
    agents-cli install
    uv run python run_cli.py eval/samples/users.rs
    uv run pytest tests/unit

- `MAS-CARD.md`: паспорт системи
- `review-team/eval/`: зразки коду, відомі дефекти й результати експерименту
- `review-team/traces/`: трасування двох справжніх запусків
- `report.pdf`: звіт
