from app.modules.cv.ai_guard import grounding_warnings


def test_grounding_flags_invented_percentage() -> None:
    warnings = grounding_warnings(
        "J'ai augmenté les ventes de +35 %.",
        "J'ai augmenté les ventes.",
    )
    assert warnings
    assert any("35" in warning for warning in warnings)


def test_grounding_allows_numbers_present_in_source() -> None:
    source = "Gestion de 12 projets en 2024, +35 % de satisfaction, 1 000 € de budget."
    generated = (
        "Pilotage de 12 projets depuis 2024 (+35 % de satisfaction) "
        "avec 1000 € de budget."
    )
    assert grounding_warnings(generated, source) == []


def test_grounding_flags_invented_currency_amount() -> None:
    warnings = grounding_warnings(
        "Budget géré : 2 500 €.",
        "Budget géré : 1 000 €.",
    )
    assert warnings
    assert any("2 500" in warning for warning in warnings)
