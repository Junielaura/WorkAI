from fastapi.testclient import TestClient

from app.modules.cv.analysis import analyze_content
from app.modules.cv.schemas import ResumeContent


def _rich_content() -> ResumeContent:
    return ResumeContent.model_validate(
        {
            "basics": {
                "first_name": "Marie",
                "last_name": "Dupont",
                "headline": "Développeuse backend senior",
                "email": "marie.dupont@example.com",
                "phone": "+33 6 12 34 56 78",
                "city": "Paris",
                "linkedin_url": "https://linkedin.com/in/marie-dupont",
            },
            "summary": (
                "Développeuse backend expérimentée spécialisée en Python et SQL. "
                "Conception d'API robustes et déploiement sur Kubernetes."
            ),
            "experiences": [
                {
                    "title": "Développeuse backend",
                    "company": "Acme",
                    "location": "Paris",
                    "start_date": "2020-01",
                    "current": True,
                    "description": "Conçu et déployé des API REST pour 200 000 utilisateurs.",
                    "achievements": [
                        "Optimisé les requêtes SQL et réduit la latence de 40%",
                        "Automatisé le déploiement avec Docker et Kubernetes",
                    ],
                },
                {
                    "title": "Analyste données",
                    "company": "DataCo",
                    "start_date": "2017-09",
                    "end_date": "2019-12",
                    "description": "Développé des tableaux de bord BI.",
                    "achievements": ["Analysé 15 millions de lignes de données"],
                },
            ],
            "education": [
                {
                    "degree": "Master informatique",
                    "school": "Université de Paris",
                    "start_date": "2015-09",
                    "end_date": "2017-06",
                }
            ],
            "skills": [
                {"name": "Python", "level": 5},
                {"name": "SQL", "level": 4},
                {"name": "Docker", "level": 4},
                {"name": "Kubernetes", "level": 3},
            ],
            "languages": [
                {"name": "Français", "level": "natif"},
                {"name": "Anglais", "level": "C1"},
            ],
            "certifications": [{"name": "AWS Certified Developer", "issuer": "AWS"}],
            "interests": [{"name": "Open source"}],
        }
    )


def test_analyze_rich_resume_matches_job_offer() -> None:
    result = analyze_content(
        _rich_content(),
        job_description=(
            "Développeur backend Python SQL Docker Kubernetes API. "
            "Terraform apprécié."
        ),
    )

    assert result.ats_score >= 80
    assert result.missing_fields == []
    assert result.job_match_score is not None
    assert result.job_match_score >= 60
    assert result.keywords is not None
    assert "python" in result.keywords.matched
    assert "sql" in result.keywords.matched
    assert "terraform" in result.keywords.missing
    assert 0.0 < result.keywords.coverage <= 1.0
    assert result.quantified_count >= 2
    assert result.quantified_ratio > 0
    assert result.action_verbs
    assert not result.date_issues
    assert not result.spelling_issues
    assert result.word_count > 0
    assert result.page_estimate >= 1.0
    assert len(result.top_fixes) <= 5


def test_analyze_empty_resume_low_score_and_missing_fields() -> None:
    result = analyze_content(ResumeContent())

    assert result.ats_score < 30
    for field in (
        "first_name",
        "last_name",
        "email",
        "phone",
        "headline",
        "summary",
        "experiences",
        "skills",
    ):
        assert field in result.missing_fields
    assert result.word_count == 0
    assert result.page_estimate == 1.0
    assert result.top_fixes


def test_analyze_detects_weak_verbs_quantification_dates_and_spelling() -> None:
    content = ResumeContent.model_validate(
        {
            "basics": {
                "first_name": "Jean",
                "last_name": "Dupont",
                "email": "jean@example.com",
                "phone": "0102030405",
                "headline": "Chargé de projet",
            },
            "summary": "Responsable de  teh  projet. Responsable de projet.",
            "experiences": [
                {
                    "title": "Chargé de projet",
                    "company": "OldCo",
                    "start_date": "2025-01",
                    "end_date": "2020-01",
                    "description": (
                        "Responsable de teh projet et developpeur recu. "
                        "Augmenté les ventes de 20%."
                    ),
                    "achievements": ["aidé l'équipe"],
                },
                {
                    "title": "Assistant",
                    "company": "OtherCo",
                    "start_date": "2019-01",
                    "end_date": "2026-12",
                    "description": "managed the team. worked on tasks.",
                },
                {
                    "title": "Stagiaire",
                    "company": "FutureCo",
                    "start_date": "2027-01",
                    "current": True,
                    "end_date": "2026-05",
                    "description": "participé aux réunions.",
                },
                {
                    "title": "Bénévole",
                    "company": "EndOnlyCo",
                    "end_date": "2026-01",
                    "description": "participated in events.",
                },
            ],
            "skills": [{"name": "Gestion de projet"}],
        }
    )

    result = analyze_content(content, job_description="")

    assert result.job_match_score is None
    assert result.keywords is None
    assert result.weak_verbs
    assert any("responsable de" in v for v in result.weak_verbs)
    assert any("managed" in v for v in result.weak_verbs)
    assert result.quantified_count >= 1
    assert 0 < result.quantified_ratio < 1
    assert result.action_verbs
    assert "start_after_end" in result.date_issues
    assert "future_start" in result.date_issues
    assert "current_with_end_date" in result.date_issues
    assert "end_without_start" in result.date_issues
    assert "overlapping_experience" in result.date_issues
    assert result.spelling_issues
    suggestions = {issue.suggestion for issue in result.spelling_issues}
    assert "the" in suggestions
    assert "développeur" in suggestions
    assert "reçu" in suggestions
    assert all(issue.context for issue in result.spelling_issues)


def test_analysis_endpoint_requires_auth(client: TestClient) -> None:
    response = client.post(
        "/api/v1/cv/analysis",
        json={"content": {}, "job_description": ""},
    )
    assert response.status_code == 401, response.text


def test_analysis_endpoint_returns_result(client: TestClient, register) -> None:
    account = register(email="cv-analysis@example.com")
    headers = {"Authorization": f"Bearer {account['access_token']}"}
    payload = {
        "content": _rich_content().model_dump(),
        "job_description": "Python SQL Docker",
        "language": "fr",
    }

    response = client.post("/api/v1/cv/analysis", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert 0 <= body["ats_score"] <= 100
    assert body["job_match_score"] is not None
    assert body["keywords"]["matched"]
    assert isinstance(body["checks"], list)
    assert len(body["top_fixes"]) <= 5
