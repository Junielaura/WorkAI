import importlib.util
from pathlib import Path

from sqlalchemy import Column, MetaData, String, Table, Uuid, create_engine, inspect

from alembic.migration import MigrationContext
from alembic.operations import Operations


def _auth(client, register, email: str) -> dict[str, str]:
    payload = register(email=email, organization_name="Org")
    return {"Authorization": f"Bearer {payload['access_token']}"}


def _load_migration():
    path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "0016_cv_intelligence.py"
    )
    spec = importlib.util.spec_from_file_location("migration_0016", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_job_description_is_persisted_and_returned(client, register) -> None:
    headers = _auth(client, register, "jd@example.com")
    job_description = "We need a Python engineer with FastAPI experience."

    created = client.post(
        "/api/v1/cv/resumes",
        json={"title": "CV Ciblé", "job_description": job_description},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["job_description"] == job_description
    resume_id = body["id"]

    updated_description = "Senior backend role: Python, PostgreSQL, Docker."
    patched = client.patch(
        f"/api/v1/cv/resumes/{resume_id}",
        json={"job_description": updated_description},
        headers=headers,
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["job_description"] == updated_description

    fetched = client.get(f"/api/v1/cv/resumes/{resume_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["job_description"] == updated_description


def test_job_description_defaults_to_empty_string(client, register) -> None:
    headers = _auth(client, register, "jd-default@example.com")
    created = client.post(
        "/api/v1/cv/resumes", json={"title": "CV Sans Offre"}, headers=headers
    )
    assert created.status_code == 201, created.text
    assert created.json()["job_description"] == ""


def test_cv_intelligence_models_are_registered() -> None:
    import app.db.models  # noqa: F401
    from app.db.base import Base

    tables = Base.metadata.tables
    assert {"resume_versions", "resume_comments", "resume_collaborators"} <= set(tables)
    assert "job_description" in tables["resumes"].columns
    assert "share_token" in tables["resumes"].columns
    for name in ("resume_versions", "resume_comments", "resume_collaborators"):
        assert "created_at" in tables[name].columns
        assert "updated_at" in tables[name].columns


def test_migration_0016_upgrade_and_downgrade() -> None:
    module = _load_migration()
    assert module.revision == "0016_cv_intelligence"
    assert module.down_revision == "0015_cover_letters"

    engine = create_engine("sqlite+pysqlite:///:memory:")
    metadata = MetaData()
    Table("users", metadata, Column("id", Uuid(), primary_key=True))
    Table("organizations", metadata, Column("id", Uuid(), primary_key=True))
    Table(
        "resumes",
        metadata,
        Column("id", Uuid(), primary_key=True),
        Column("title", String(length=120), nullable=False),
    )
    metadata.create_all(engine)

    with engine.begin() as conn:
        module.op = Operations(MigrationContext.configure(conn))
        module.upgrade()

    inspector = inspect(engine)
    assert "job_description" in {c["name"] for c in inspector.get_columns("resumes")}
    assert "share_token" in {c["name"] for c in inspector.get_columns("resumes")}
    indexes = {ix["name"]: ix for ix in inspector.get_indexes("resumes")}
    assert "ix_resumes_share_token" in indexes
    assert indexes["ix_resumes_share_token"]["unique"]

    assert {"resume_versions", "resume_comments", "resume_collaborators"} <= set(
        inspector.get_table_names()
    )
    assert {
        "resume_id",
        "created_by",
        "label",
        "source",
        "snapshot",
        "created_at",
        "updated_at",
    } <= {c["name"] for c in inspector.get_columns("resume_versions")}
    assert {
        "resume_id",
        "author_id",
        "section_key",
        "body",
        "resolved",
        "created_at",
        "updated_at",
    } <= {c["name"] for c in inspector.get_columns("resume_comments")}
    assert {
        "resume_id",
        "user_id",
        "role",
        "created_at",
        "updated_at",
    } <= {c["name"] for c in inspector.get_columns("resume_collaborators")}

    with engine.begin() as conn:
        module.op = Operations(MigrationContext.configure(conn))
        module.downgrade()

    inspector = inspect(engine)
    resume_columns = {c["name"] for c in inspector.get_columns("resumes")}
    assert "job_description" not in resume_columns
    assert "share_token" not in resume_columns
    assert "ix_resumes_share_token" not in {
        ix["name"] for ix in inspector.get_indexes("resumes")
    }
    assert not (
        {"resume_versions", "resume_comments", "resume_collaborators"}
        & set(inspector.get_table_names())
    )
