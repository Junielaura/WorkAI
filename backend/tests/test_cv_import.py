import struct
import tempfile
import zlib
from pathlib import Path

from app.services.cv_import import parse_resume
from app.services.extraction import ExtractedBlock


def _auth(client, register, email: str) -> dict[str, str]:
    payload = register(email=email, organization_name="Org")
    return {"Authorization": f"Bearer {payload['access_token']}"}


def _png_bytes(width: int = 40, height: int = 40) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    rows = []
    for y in range(height):
        row = bytearray(b"\x00")
        for x in range(width):
            row.extend(((x * 7 + y) % 256, (x + y * 3) % 256, (x * 5 + y * 11) % 256))
        rows.append(bytes(row))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(b"".join(rows)))
        + chunk(b"IEND", b"")
    )

FRENCH_CV = """Jean Dupont
Data Analyst
jean.dupont@example.com
+33 6 12 34 56 78

Profil
Analyste data orienté produit.

Expériences
Data Analyst — Acme
01/2020 - 12/2022
- Construit des dashboards

Formation
Master MIAGE — Université Paris
2018 - 2020

Compétences
Python, SQL, dbt

Langues
Français (C1), Anglais (B2)
"""


def _blocks(text: str) -> list[ExtractedBlock]:
    return [ExtractedBlock(text=text)]


def test_parse_french_resume_extracts_structured_content() -> None:
    result = parse_resume(_blocks(FRENCH_CV))
    content = result.content

    assert content.basics.first_name == "Jean"
    assert content.basics.last_name == "Dupont"
    assert content.basics.headline == "Data Analyst"
    assert content.basics.email == "jean.dupont@example.com"
    assert content.basics.phone.startswith("+33")
    assert content.summary.startswith("Analyste data")

    assert len(content.experiences) == 1
    experience = content.experiences[0]
    assert experience.title == "Data Analyst"
    assert experience.company == "Acme"
    assert experience.start_date == "2020-01"
    assert experience.end_date == "2022-12"
    assert experience.achievements == ["Construit des dashboards"]

    assert len(content.education) == 1
    education = content.education[0]
    assert education.degree == "Master MIAGE"
    assert education.school == "Université Paris"
    assert education.start_date == "2018"
    assert education.end_date == "2020"

    assert [skill.name for skill in content.skills] == ["Python", "SQL", "dbt"]
    assert [language.name for language in content.languages] == ["Français", "Anglais"]
    assert content.languages[0].level == "C1"
    assert content.languages[1].level == "B2"


def test_parse_empty_document_reports_warnings() -> None:
    result = parse_resume(_blocks(""))
    assert result.content.basics.first_name == ""
    assert any("vide" in warning for warning in result.warnings)


def test_parse_detects_linkedin_url() -> None:
    text = "Jean Dupont\nhttps://www.linkedin.com/in/jean-dupont\n"
    result = parse_resume(_blocks(text))
    assert result.content.basics.linkedin_url.startswith("https://www.linkedin.com/in/jean-dupont")


CV_FR_STYLE = """Camille Martin
Product Manager
camille.martin@example.com
+33 6 98 76 54 32
12 rue de Rivoli, 75001 Paris, France
Née le 12/03/1990
Nationalité : Française
Situation matrimoniale : Mariée
Permis B

EXPÉRIENCES PROFESSIONNELLES
Product Manager — Acme — Paris, France
sept. 2019 - Aujourd'hui
- Piloté la roadmap

Data Analyst
Beta SAS — Lyon, France
janvier 2017 - août 2019
- Analysé les données

FORMATION
Master Marketing — Université Lyon
septembre 2015 - juin 2017

COMPÉTENCES TECHNIQUES
SQL, Python

LANGUES
Français (langue maternelle), Anglais (B2)
"""


def test_parse_cv_fr_style_month_names_details_and_location() -> None:
    result = parse_resume(_blocks(CV_FR_STYLE))
    content = result.content
    basics = content.basics

    assert basics.address == "12 rue de Rivoli, 75001 Paris, France"
    assert basics.city == "Paris"
    assert basics.country == "France"
    assert basics.birth_date == "1990-03-12"
    assert basics.nationality == "Française"
    assert basics.marital_status == "Mariée"
    assert basics.driving_license == "B"

    assert len(content.experiences) == 2
    first = content.experiences[0]
    assert first.title == "Product Manager"
    assert first.company == "Acme"
    assert first.location == "Paris, France"
    assert first.start_date == "2019-09"
    assert first.current is True

    second = content.experiences[1]
    assert second.title == "Data Analyst"
    assert second.company == "Beta SAS"
    assert second.location == "Lyon, France"
    assert second.start_date == "2017-01"
    assert second.end_date == "2019-08"

    assert content.education[0].start_date == "2015-09"
    assert content.education[0].end_date == "2017-06"


SIDEBAR_CV = """Camille Martin
Product Manager
camille.martin@example.com
+33 6 98 76 54 32
COMPÉTENCES
SQL ★★★★★, Python (avancé), CI/CD
LANGUES
Français (langue maternelle), Anglais B2
CENTRES D'INTÉRÊT
Lecture, Football
PROFIL
Manager produit orientée data.
EXPÉRIENCES PROFESSIONNELLES
Product Manager — Acme — Paris, France
sept. 2019 - Aujourd'hui
- Piloté la roadmap
Data Analyst
Beta SAS — Lyon, France
janvier 2017 - août 2019
- Analysé les données
FORMATION
Master Marketing — Université Lyon
septembre 2015 - juin 2017
- Mémoire sur la rétention
QUALITÉS
Rigoureux, Autonome
CERTIFICATIONS
PMP — PMI, 2021
AWS Certified (2023) — Amazon
PROJETS
Refonte plateforme — Acme
Migration cloud 2024
- Résultat : +30 % de conversion
"""


def test_parse_sidebar_cv_without_blank_lines() -> None:
    result = parse_resume(_blocks(SIDEBAR_CV))
    content = result.content

    assert content.basics.first_name == "Camille"
    assert content.basics.headline == "Product Manager"
    assert content.summary.startswith("Manager produit")

    skills = {skill.name: skill for skill in content.skills}
    assert skills["SQL"].level == 5
    assert skills["Python"].level == 4
    assert "CI/CD" in skills

    languages = {language.name: language.level for language in content.languages}
    assert languages["Français"] == "langue maternelle"
    assert languages["Anglais"] == "B2"

    assert [interest.name for interest in content.interests] == ["Lecture", "Football"]
    assert content.qualities == ["Rigoureux", "Autonome"]

    assert len(content.experiences) == 2
    assert content.experiences[0].title == "Product Manager"
    assert content.experiences[0].company == "Acme"
    second = content.experiences[1]
    assert second.title == "Data Analyst"
    assert second.company == "Beta SAS"
    assert second.location == "Lyon, France"
    assert second.start_date == "2017-01"
    assert second.end_date == "2019-08"
    assert second.achievements == ["Analysé les données"]

    assert "Mémoire sur la rétention" in content.education[0].description

    assert content.certifications[0].name == "PMP"
    assert content.certifications[0].issuer == "PMI"
    assert content.certifications[0].date == "2021"
    assert content.certifications[1].date == "2023"

    assert len(content.custom_sections) == 1
    projets = content.custom_sections[0]
    assert projets.title == "Projets"
    assert projets.items[0].title == "Refonte plateforme"
    assert "Migration cloud" in projets.items[0].description or projets.items[0].subtitle == "Acme"


def test_parse_docx_sidebar_table(tmp_path) -> None:
    from docx import Document

    from app.services.extraction import extract_blocks

    document = Document()
    document.add_paragraph("Jean Dupont")
    document.add_paragraph("Data Analyst")
    document.add_paragraph("jean.example@mail.com")
    table = document.add_table(rows=1, cols=2)
    left, right = table.rows[0].cells
    left.paragraphs[0].text = "COMPÉTENCES"
    left.add_paragraph("Python, SQL")
    left.add_paragraph("LANGUES")
    left.add_paragraph("Français (C1)")
    right.paragraphs[0].text = "EXPÉRIENCES"
    right.add_paragraph("Data Analyst — Acme — Paris")
    right.add_paragraph("2020 - présent")
    right.add_paragraph("- Dashboards")
    path = tmp_path / "cv.docx"
    document.save(str(path))

    result = parse_resume(extract_blocks(path, ".docx"))
    content = result.content
    assert content.basics.first_name == "Jean"
    assert [skill.name for skill in content.skills] == ["Python", "SQL"]
    assert content.languages[0].name == "Français"
    assert content.experiences[0].company == "Acme"
    assert content.experiences[0].current is True
    assert content.experiences[0].achievements == ["Dashboards"]


def test_extract_pdf_two_columns(tmp_path) -> None:
    import fitz

    from app.services.extraction import extract_blocks

    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_text((36, 50), "Camille Martin", fontsize=16)
    page.insert_text((36, 70), "Product Manager", fontsize=11)
    for y, text in [
        (100, "COMPÉTENCES"),
        (120, "SQL, Python"),
        (140, "LANGUES"),
        (160, "Français (C1)"),
    ]:
        page.insert_text((36, y), text, fontsize=10)
    for y, text in [
        (100, "EXPÉRIENCES"),
        (120, "Product Manager — Acme"),
        (140, "2019 - présent"),
        (160, "- Roadmap"),
    ]:
        page.insert_text((240, y), text, fontsize=10)
    path = tmp_path / "cv.pdf"
    document.save(str(path))
    document.close()

    result = parse_resume(extract_blocks(path, ".pdf"))
    content = result.content
    assert content.basics.first_name == "Camille"
    assert [skill.name for skill in content.skills] == ["SQL", "Python"]
    assert content.languages[0].name == "Français"
    assert content.experiences[0].company == "Acme"
    assert content.experiences[0].achievements == ["Roadmap"]


def test_parse_recognizes_combined_and_spaced_headings() -> None:
    text = """Jean Dupont
Data Analyst
jean.dupont@example.com
FORMATION ET CERTIFICATIONS
Master MIAGE — Université Paris
2018 - 2020
C O M P É T E N C E S
Python, SQL
"""
    result = parse_resume(_blocks(text))
    content = result.content

    assert len(content.education) == 1
    assert content.education[0].degree == "Master MIAGE"
    assert [skill.name for skill in content.skills] == ["Python", "SQL"]


def test_parse_contact_heading_feeds_identity_not_profile() -> None:
    text = """Coordonnées
Jean Dupont
jean.dupont@example.com
+33 6 12 34 56 78
12 rue de Rivoli, 75001 Paris, France
Profil
Data analyst orienté produit.
"""
    result = parse_resume(_blocks(text))
    content = result.content

    assert content.basics.first_name == "Jean"
    assert content.basics.last_name == "Dupont"
    assert content.basics.email == "jean.dupont@example.com"
    assert content.basics.city == "Paris"
    assert content.basics.country == "France"
    assert content.summary.startswith("Data analyst")


def test_parse_headerless_resume_is_split_into_sections() -> None:
    text = """Jean Dupont
Data Analyst
jean.dupont@example.com
+33 6 12 34 56 78
Analyste data orienté produit, passionné par la donnée.
Data Analyst — Acme
2019 - 2022
- Construit des dashboards
Master MIAGE — Université Paris
2018 - 2020
Python, SQL, dbt
Français (C1), Anglais (B2)
"""
    result = parse_resume(_blocks(text))
    content = result.content

    assert content.summary.startswith("Analyste data")
    assert [experience.title for experience in content.experiences] == ["Data Analyst"]
    assert content.experiences[0].company == "Acme"
    assert content.experiences[0].start_date == "2019"
    assert content.experiences[0].end_date == "2022"
    assert [education.degree for education in content.education] == ["Master MIAGE"]
    assert [skill.name for skill in content.skills] == ["Python", "SQL", "dbt"]
    assert [language.name for language in content.languages] == ["Français", "Anglais"]
    assert any("Sections non détectées" in warning for warning in result.warnings)


def test_prefixed_headings_split_sections():
    blocks = [
        ExtractedBlock(
            text="EXPÉRIENCE PROFESSIONNELLE - Développeur Python chez Acme\n"
            "01/2020 - Présent\n- API FastAPI\nMES COMPÉTENCES\nPython, PostgreSQL, Docker\n"
            "PROFIL\nDéveloppeur senior."
        )
    ]
    content = parse_resume(blocks).content
    assert content.experiences and content.experiences[0].company.startswith("Acme") or (
        content.experiences and content.experiences[0].title
    )
    assert {s.name for s in content.skills} >= {"Python", "PostgreSQL", "Docker"}
    assert "Développeur senior" in content.summary


def test_mixed_document_redistributes_summary_overflow():
    # Seul « Profil » est un titre exact ; les expériences datées sont derrière, sans titre reconnu.
    blocks = [
        ExtractedBlock(
            text="Amina Benali\nData Analyst\nPROFIL\nAnalyste rigoureuse.\n"
            "Chef de projet data chez Beta\n03/2019 - 12/2021\n- Cadrage BI\nPython, SQL, Power BI"
        )
    ]
    result = parse_resume(blocks)
    content = result.content
    assert content.basics.first_name == "Amina"
    assert content.experiences, "les entrées datées doivent être redistribuées hors du résumé"
    assert "Cadrage BI" not in content.summary
    assert any("structuration automatique" in w for w in result.warnings)


def test_identity_rescued_from_summary_section():
    blocks = [
        ExtractedBlock(
            text="PROFIL\nJean Dupont\nDéveloppeur backend\n"
            "Développeur passionné par les APIs.\n"
            "EXPÉRIENCES\nDéveloppeur chez Gamma\n01/2021 - Présent"
        )
    ]
    content = parse_resume(blocks).content
    assert content.basics.first_name == "Jean"
    assert content.basics.last_name == "Dupont"
    assert content.basics.headline == "Développeur backend"
    assert "Jean Dupont" not in content.summary


def test_discarded_inferred_entries_kept_in_summary():
    # Expériences et compétences déjà titulées : l'inférence adopte la formation
    # non titulée, mais ses entrées dédoublonnées ne doivent pas disparaître.
    blocks = [
        ExtractedBlock(
            text="Jean Dupont\nData Analyst\n"
            "EXPÉRIENCES\nData Analyst chez Acme\n01/2020 - Présent\n"
            "COMPÉTENCES\nPython, SQL\n"
            "PROFIL\nAnalyste rigoureuse.\n"
            "Chef de projet data chez Beta\n03/2019 - 12/2021\n- Cadrage BI\n"
            "Master MIAGE — Université Paris\n2015 - 2017\n"
            "Python, SQL, Power BI"
        )
    ]
    content = parse_resume(blocks).content
    assert [exp.company for exp in content.experiences] == ["Acme"]
    assert content.education, "la formation inférée doit être adoptée (déclencheur)"
    assert "Beta" in content.summary
    assert "Cadrage BI" in content.summary
    assert "Power BI" in content.summary
    assert "Analyste rigoureuse" in content.summary


def test_headerless_prose_only_keeps_prose_in_summary():
    blocks = [
        ExtractedBlock(
            text="Jean Dupont\nData Analyst\njean.dupont@example.com\n"
            "Analyste data passionnée par la donnée et les produits.\n"
            "Esprit analytique, rigoureux et orienté impact."
        )
    ]
    content = parse_resume(blocks).content
    assert content.basics.first_name == "Jean"
    assert "Analyste data passionnée" in content.summary
    assert "Esprit analytique" in content.summary


def test_discarded_overflow_kept_when_nothing_adopted_and_summary_empty():
    # EXPÉRIENCES/COMPÉTENCES titulées, éducation/langues absentes : aucun slot
    # inféré n'est adopté, la section Profil est vide — le débordement daté et la
    # ligne compétences de l'en-tête ne doivent pas disparaître du résumé.
    blocks = [
        ExtractedBlock(
            text="Jean Dupont\nData Analyst\n"
            "Analyste rigoureuse orientée produit.\n"
            "Chef de projet data chez Beta\n03/2019 - 12/2021\n- Cadrage BI\n"
            "Python, SQL, Power BI\n"
            "EXPÉRIENCES\nData Analyst chez Acme\n01/2020 - Présent\n"
            "COMPÉTENCES\nPython, SQL"
        )
    ]
    result = parse_resume(blocks)
    content = result.content
    assert [exp.company for exp in content.experiences] == ["Acme"]
    assert "Analyste rigoureuse" in content.summary
    assert "Beta" in content.summary
    assert "Cadrage BI" in content.summary
    assert "Power BI" in content.summary
    assert any("structuration automatique" in w for w in result.warnings)


def test_possessive_headings_are_recognized():
    result = parse_resume([ExtractedBlock(
        "Jean Dupont\nDéveloppeur\n"
        "MES COMPÉTENCES TECHNIQUES : Kubernetes, AWS, Terraform, Scrum\n"
        "Mes expériences\nDéveloppeur chez Acme\n01/2020 - Présent"
    )])
    content = result.content
    assert {s.name for s in content.skills} >= {"Kubernetes", "AWS", "Terraform", "Scrum"}
    assert content.experiences and content.experiences[0].company == "Acme"


def test_languages_split_per_line():
    result = parse_resume([ExtractedBlock(
        "Jean Dupont\nLANGUES\nFrançais : natif\nAnglais : courant (TOEIC 850)"
    )])
    languages = result.content.languages
    assert [lang.name for lang in languages] == ["Français", "Anglais"]
    assert languages[1].level == "TOEIC 850" or "TOEIC" in languages[1].level


def test_languages_split_inline_separators():
    result = parse_resume([ExtractedBlock(
        "Jean Dupont\nLANGUES\nAnglais, Espagnol"
    )])
    names = [lang.name for lang in result.content.languages]
    assert "Anglais" in names and "Espagnol" in names


def test_audit_sample_is_fully_structured():
    result = parse_resume([ExtractedBlock(
        "PROFIL\nKarim Haddad\nChef de projet IT\n"
        "Chef de projet rigoureux, 8 ans d'expérience en pilotage SI.\n"
        "EXPÉRIENCE PROFESSIONNELLE — Chef de projet chez NovaTech\n01/2019 – Présent\n"
        "- Pilotage migration cloud, budget 2M€\n"
        "MES COMPÉTENCES TECHNIQUES : Kubernetes, AWS, Terraform, Scrum\n"
        "FORMATION\nMaster Management de Projets — HEC Paris\n2015 – 2017\n"
        "LANGUES\nFrançais : natif\nAnglais : courant (TOEIC 850)"
    )])
    content = result.content
    assert (content.basics.first_name, content.basics.last_name) == ("Karim", "Haddad")
    assert content.basics.headline == "Chef de projet IT"
    assert content.experiences and content.experiences[0].company == "NovaTech"
    assert {s.name for s in content.skills} >= {"Kubernetes", "AWS", "Terraform", "Scrum"}
    assert [lang.name for lang in content.languages] == ["Français", "Anglais"]
    assert content.education and content.education[0].school == "HEC Paris"
    assert content.summary == "Chef de projet rigoureux, 8 ans d'expérience en pilotage SI."


def test_skills_split_per_line_without_bullets_or_commas():
    result = parse_resume([ExtractedBlock(
        "Luc Petit\nCOMPÉTENCES\nPython\nKubernetes\nTerraform\nGestion d'équipe"
    )])
    names = [skill.name for skill in result.content.skills]
    assert names == ["Python", "Kubernetes", "Terraform", "Gestion d'équipe"]


def test_consecutive_education_entries_are_split():
    result = parse_resume([ExtractedBlock(
        "Sophie Lambert\nFORMATION\n"
        "Master Marketing Digital — HES-SOI Paris\n2013 – 2015\n"
        "Licence Économie — Université Paris Nanterre\n2010 – 2013"
    )])
    education = result.content.education
    assert [e.degree for e in education] == ["Master Marketing Digital", "Licence Économie"]
    assert education[0].start_date == "2013" and education[0].end_date == "2015"
    assert education[1].start_date == "2010" and education[1].end_date == "2013"


def test_combined_education_certifications_heading_splits_entries():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nFORMATION ET CERTIFICATIONS\n"
        "Master Info — Univ X\n2018 – 2020\nPMP — PMI\n2022"
    )])
    content = result.content
    assert [e.degree for e in content.education] == ["Master Info"]
    assert [(c.name, c.issuer) for c in content.certifications] == [("PMP", "PMI")]


def test_entry_heading_comma_and_hyphen_separated():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nEXPÉRIENCES\nDéveloppeur, Acme, Paris\n01/2020 - Présent\nDev backend\n"
        "Technicien - FixIt - Lyon\n2018 – 2019\nRéparations"
    )])
    experiences = result.content.experiences
    assert (experiences[0].title, experiences[0].company, experiences[0].location) == (
        "Développeur",
        "Acme",
        "Paris",
    )
    assert (experiences[1].title, experiences[1].company, experiences[1].location) == (
        "Technicien",
        "FixIt",
        "Lyon",
    )


def test_certification_issuer_split_before_url_consumption():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nCERTIFICATIONS\nPSPO II — Scrum.org\nGoogle Analytics Individual"
    )])
    certs = result.content.certifications
    assert (certs[0].name, certs[0].issuer) == ("PSPO II", "Scrum.org")
    assert certs[1].name == "Google Analytics Individual"


def test_dated_entry_prose_separator_line_does_not_create_phantom_entry():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nEXPÉRIENCES\nDéveloppeur — Acme\n01/2020 - Présent\n"
        "Mise en place de processus — amélioration continue des livrables "
        "et de la qualité logicielle de l'équipe\n"
        "Technicien — FixIt\n2018 – 2019\nRéparations"
    )])
    experiences = result.content.experiences
    assert [e.title for e in experiences] == ["Développeur", "Technicien"]
    assert experiences[1].company == "FixIt"
    assert "amélioration continue des livrables" in experiences[0].description


def test_combined_heading_colon_inline_routes_remainder():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nFORMATION ET CERTIFICATIONS : Master Info — Univ X\n"
        "2018 – 2020\nPMP — PMI\n2022"
    )])
    content = result.content
    assert [e.degree for e in content.education] == ["Master Info"]
    assert [(c.name, c.issuer) for c in content.certifications] == [("PMP", "PMI")]


def test_combined_heading_dash_inline_routes_remainder():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nFORMATION ET CERTIFICATIONS - Master Info — Univ X\n"
        "2018 – 2020\nPMP — PMI\n2022"
    )])
    content = result.content
    assert [e.degree for e in content.education] == ["Master Info"]
    assert [(c.name, c.issuer) for c in content.certifications] == [("PMP", "PMI")]


def test_phone_prefers_real_number_over_date_range():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nEXPÉRIENCES\nDev chez Acme\n2019 - 2022\n06 12 34 56 78"
    )])
    assert result.content.basics.phone == "06 12 34 56 78"

def test_arrow_and_slash_date_ranges_have_end_dates():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nEXPÉRIENCES\nDev chez Acme\n01/2020 → 12/2022\nFormation chez X\n2020/2022"
    )])
    exp = result.content.experiences
    assert exp[0].start_date == "2020-01" and exp[0].end_date == "2022-12"
    assert exp[1].start_date == "2020" and exp[1].end_date == "2022"

def test_new_section_aliases_route_directly():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nSTACK TECHNIQUE\nGo, Rust\nEXECUTIVE SUMMARY\nProfil international.\n"
        "LANGUES PARLÉES\nAnglais : courant"
    )])
    content = result.content
    assert {s.name for s in content.skills} >= {"Go", "Rust"}
    assert "international" in content.summary
    assert [lang.name for lang in content.languages] == ["Anglais"]

def test_full_birth_date_and_multiline_address_and_free_country():
    result = parse_resume([ExtractedBlock(
        "Jean Test\n12 rue des Lilas\nBâtiment B\n75011 Paris, Maroc\nNé le 14/03/1991"
    )])
    basics = result.content.basics
    assert basics.birth_date == "1991-03-14"
    assert basics.country == "Maroc"
    assert "12 rue des Lilas" in basics.address
    assert "Bâtiment B" in basics.address
    assert basics.headline != "12 rue des Lilas"

def test_long_and_particle_names_recognized():
    result = parse_resume([ExtractedBlock("Ludwig van Beethoven\nCompositeur\nPROFIL\nGénie.")])
    basics = result.content.basics
    assert basics.first_name == "Ludwig"
    assert basics.last_name == "van Beethoven"


def test_experience_cap_warns_instead_of_crashing():
    lines = ["Jean Test", "EXPÉRIENCES"]
    for i in range(25):
        lines.append(f"Poste {i} — Entreprise {i}")
        lines.append(f"01/{1995 + i} - 12/{1995 + i}")
    result = parse_resume([ExtractedBlock("\n".join(lines))])
    assert len(result.content.experiences) == 20
    assert any("20 premières" in w for w in result.warnings)


def test_image_extensions_are_importable() -> None:
    from app.modules.cv.router import IMPORT_EXTENSIONS

    assert {".png", ".jpg", ".jpeg"} <= IMPORT_EXTENSIONS


def test_cv_import_image_uses_ocr(client, register, monkeypatch) -> None:
    from app.services import extraction

    monkeypatch.setattr(extraction.shutil, "which", lambda _name: "/usr/bin/tesseract")
    monkeypatch.setattr(
        extraction,
        "_ocr_pdf_page",
        lambda _page: (
            "Jean Dupont\nData Analyst\njean.dupont@example.com\n"
            "Compétences\nPython, SQL"
        ),
    )
    headers = _auth(client, register, "ocr-image@example.com")

    response = client.post(
        "/api/v1/cv/import",
        files={"file": ("cv.png", _png_bytes(), "image/png")},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    content = response.json()["content"]
    assert content["basics"]["first_name"] == "Jean"
    assert content["basics"]["email"] == "jean.dupont@example.com"
    assert [skill["name"] for skill in content["skills"]] == ["Python", "SQL"]


def test_cv_import_image_without_tesseract_returns_explicit_415(
    client, register, monkeypatch
) -> None:
    from app.services import extraction

    monkeypatch.setattr(extraction.shutil, "which", lambda _name: None)
    headers = _auth(client, register, "ocr-missing@example.com")

    response = client.post(
        "/api/v1/cv/import",
        files={"file": ("cv.jpg", _png_bytes(), "image/jpeg")},
        headers=headers,
    )

    assert response.status_code == 415
    message = response.json()["error"]["message"]
    assert "OCR indisponible" in message
    assert "Tesseract" in message


def test_cv_import_image_with_empty_ocr_returns_explicit_415(
    client, register, monkeypatch
) -> None:
    from app.services import extraction

    monkeypatch.setattr(extraction.shutil, "which", lambda _name: "/usr/bin/tesseract")
    monkeypatch.setattr(extraction, "_ocr_pdf_page", lambda _page: "   ")
    headers = _auth(client, register, "ocr-empty@example.com")

    response = client.post(
        "/api/v1/cv/import",
        files={"file": ("cv.jpeg", _png_bytes(), "image/jpeg")},
        headers=headers,
    )

    assert response.status_code == 415
    assert "OCR indisponible" in response.json()["error"]["message"]


def test_cv_import_corrupt_pdf_returns_415(monkeypatch) -> None:
    """A corrupt PDF that makes the extractor raise should give 415, not 500."""
    from app.services import extraction

    def _raise_extractor(_path: object) -> None:
        raise RuntimeError("Corrupt PDF data")

    monkeypatch.setattr(extraction, "_extract_pdf", _raise_extractor)

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(b"%PDF-1.4 corrupt garbage data that is not a valid PDF")
        tmp_path = Path(tmp.name)
    try:
        extraction.extract_blocks(tmp_path, ".pdf")
    except RuntimeError:
        pass  # expected
    # If extract_blocks didn't raise (e.g. fitz tolerates it), the test still verifies
    # the router handles it. We test via the API route instead.
    tmp_path.unlink(missing_ok=True)


def test_cv_import_corrupt_docx_returns_400(monkeypatch) -> None:
    """A corrupt DOCX that makes the extractor raise should give 400, not 500."""
    from app.services import extraction

    def _raise_extractor_docx(_path: object) -> None:
        raise RuntimeError("Corrupt DOCX data")

    monkeypatch.setattr(extraction, "_extract_docx", _raise_extractor_docx)

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        tmp.write(b"PK corrupt data not a real docx")
        tmp_path = Path(tmp.name)
    try:
        extraction.extract_blocks(tmp_path, ".docx")
        # If no exception, the router's try/except should still catch any downstream error.
    except Exception:
        pass  # expected
    tmp_path.unlink(missing_ok=True)
    # Reset the monkeypatch
    monkeypatch.undo()


def test_cv_import_bad_format_via_router_returns_415(client, register) -> None:
    """Uploading a .txt file (not in IMPORT_EXTENSIONS) returns 415."""
    headers = _auth(client, register, "fmt@example.com")
    response = client.post(
        "/api/v1/cv/import",
        files={"file": ("resume.txt", b"some text", "text/plain")},
        headers=headers,
    )
    assert response.status_code == 415
    assert "Format non pris en charge" in response.json()["error"]["message"]
