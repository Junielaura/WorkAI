from app.services.classification import DOCUMENT_TYPES, ClassificationResult, classify


def test_classify_invoice():
    result = classify(
        "Facture n° 2026-001 total à payer 1200 euros tva 20%",
        "facture.pdf",
        ".pdf",
    )
    assert isinstance(result, ClassificationResult)
    assert result.document_type == "invoice"
    assert 0.0 < result.confidence <= 1.0


def test_classify_report():
    result = classify(
        "Rapport trimestriel 2026 analyse des résultats et indicateurs",
        "rapport.pdf",
        ".pdf",
    )
    assert isinstance(result, ClassificationResult)
    assert result.document_type == "report"


def test_classify_meeting_notes():
    result = classify(
        "Compte rendu réunion participants décisions actions à suivre",
        "meeting.pdf",
        ".pdf",
    )
    assert isinstance(result, ClassificationResult)
    assert result.document_type == "meeting_notes"


def test_classify_administrative():
    result = classify(
        "Convention politique procédure administrative formulaire",
        "admin.pdf",
        ".pdf",
    )
    assert isinstance(result, ClassificationResult)
    assert result.document_type == "administrative"


def test_classify_data_table_csv():
    result = classify(
        "Mois;Montant;Region",
        "ventes.csv",
        ".csv",
    )
    assert isinstance(result, ClassificationResult)
    assert result.document_type == "data_table"


def test_classify_other():
    result = classify(
        "Some random text without specific keywords",
        "document.pdf",
        ".pdf",
    )
    assert isinstance(result, ClassificationResult)
    assert result.document_type == "other"
    assert result.confidence == 0.2


def test_classify_empty_text():
    result = classify(
        "",
        "document.pdf",
        ".pdf",
    )
    assert isinstance(result, ClassificationResult)
    assert result.document_type == "other"
    assert result.confidence == 0.2


def test_classify_xlsx():
    result = classify(
        "Montant;Region;Date",
        "ventes.xlsx",
        ".xlsx",
    )
    assert isinstance(result, ClassificationResult)
    assert result.document_type == "data_table"
    assert result.confidence == 0.9


def test_classify_keyword_count_affects_confidence():
    """Higher keyword count should yield higher confidence."""
    high_score = classify(
        "facture total à payer tva échéance fournisseur règlement",
        "facture.pdf",
        ".pdf",
    )
    low_score = classify(
        "juste un document quelconque sans rapport",
        "document.pdf",
        ".pdf",
    )
    assert high_score.confidence > low_score.confidence


def test_classify_all_keywords_present():
    """All keywords present should give high confidence."""
    text = "facture total à payer tva échéance fournisseur règlement"
    result = classify(text, "facture.pdf", ".pdf")
    assert result.document_type == "invoice"
    assert result.confidence > 0.5


def test_docUMENT_TYPES_enum():
    """All document types should be valid."""
    for dt in DOCUMENT_TYPES:
        assert dt in ("report", "invoice", "data_table", "meeting_notes", "administrative", "other")

