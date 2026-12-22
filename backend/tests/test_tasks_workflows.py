from fastapi.testclient import TestClient


def _headers(token: str, org_id: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Organization-Id": org_id}


def test_task_crud_comments_and_filters(client: TestClient, register) -> None:
    account = register(email="task-owner@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    created = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "title": "Préparer le comité de direction",
            "description": "Rassembler les KPI du mois.",
            "priority": "high",
            "due_date": "2026-12-20",
        },
    )
    assert created.status_code == 201, created.text
    task = created.json()
    assert task["status"] == "todo"
    assert task["priority"] == "high"
    assert task["comment_count"] == 0

    listed = client.get("/api/v1/tasks?status=todo", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    updated = client.patch(
        f"/api/v1/tasks/{task['id']}",
        headers=headers,
        json={"status": "in_progress", "assignee_id": account["user_id"]},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "in_progress"
    assert updated.json()["assignee_id"] == account["user_id"]

    comment = client.post(
        f"/api/v1/tasks/{task['id']}/comments",
        headers=headers,
        json={"body": "Première version disponible."},
    )
    assert comment.status_code == 201, comment.text
    comments = client.get(f"/api/v1/tasks/{task['id']}/comments", headers=headers)
    assert comments.status_code == 200
    assert len(comments.json()) == 1

    invalid = client.patch(
        f"/api/v1/tasks/{task['id']}",
        headers=headers,
        json={"status": "unknown"},
    )
    assert invalid.status_code == 422

    deleted = client.delete(f"/api/v1/tasks/{task['id']}", headers=headers)
    assert deleted.status_code == 204


def test_reader_cannot_create_tasks(client: TestClient, register) -> None:
    owner = register(email="task-owner-r@example.com", organization_name="Tasks R")
    reader = register(email="task-reader@example.com", organization_name="Reader Tasks")
    client.post(
        "/api/v1/organizations/current/members",
        headers=_headers(owner["access_token"], owner["organization_id"]),
        json={"email": "task-reader@example.com", "role": "reader"},
    )
    reader_headers = _headers(reader["access_token"], owner["organization_id"])
    denied = client.post(
        "/api/v1/tasks", headers=reader_headers, json={"title": "Interdit"}
    )
    assert denied.status_code == 403
    assert client.get("/api/v1/tasks", headers=reader_headers).status_code == 200


def test_workflow_validation_simulation_publication_and_idempotent_run(
    client: TestClient, register
) -> None:
    account = register(email="workflow-owner@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    created = client.post(
        "/api/v1/workflows",
        headers=headers,
        json={
            "name": "Préparer le comité mensuel",
            "description": "Crée une tâche et notifie le propriétaire.",
            "steps": [
                {
                    "type": "create_task",
                    "config": {
                        "title": "Compiler les KPI du mois",
                        "priority": "high",
                    },
                },
                {
                    "type": "notification",
                    "config": {
                        "title": "Comité prêt",
                        "body": "La tâche de préparation a été créée.",
                    },
                },
            ],
        },
    )
    assert created.status_code == 201, created.text
    workflow = created.json()
    assert workflow["status"] == "draft"
    assert workflow["version"] == 1

    validated = client.post(
        f"/api/v1/workflows/{workflow['id']}/validate", headers=headers
    )
    assert validated.status_code == 200, validated.text
    assert validated.json()["valid"] is True

    simulated = client.post(
        f"/api/v1/workflows/{workflow['id']}/simulate", headers=headers
    )
    assert simulated.status_code == 200, simulated.text
    assert len(simulated.json()["actions"]) == 2

    draft_run = client.post(f"/api/v1/workflows/{workflow['id']}/run", headers=headers)
    assert draft_run.status_code == 400

    published = client.post(
        f"/api/v1/workflows/{workflow['id']}/publish", headers=headers
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"

    first = client.post(
        f"/api/v1/workflows/{workflow['id']}/run",
        headers=headers,
        json={"idempotency_key": "comite-2026-12"},
    )
    assert first.status_code == 200, first.text
    assert first.json()["status"] == "succeeded"
    second = client.post(
        f"/api/v1/workflows/{workflow['id']}/run",
        headers=headers,
        json={"idempotency_key": "comite-2026-12"},
    )
    assert second.status_code == 200, second.text
    assert second.json()["id"] == first.json()["id"]

    runs = client.get(f"/api/v1/workflows/{workflow['id']}/runs", headers=headers)
    assert runs.status_code == 200
    assert len(runs.json()) == 1

    tasks = client.get("/api/v1/tasks", headers=headers)
    assert tasks.json()["total"] == 1


def test_scheduled_workflow_runs_once_per_hour(
    client: TestClient, register, db_session
) -> None:
    from app.modules.workflows import service as workflow_service

    account = register(email="scheduled-workflow@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    created = client.post(
        "/api/v1/workflows",
        headers=headers,
        json={
            "name": "Rappel automatique",
            "trigger_type": "schedule",
            "steps": [{"type": "noop", "config": {}}],
        },
    )
    assert created.status_code == 201, created.text
    workflow = created.json()
    assert workflow["trigger_type"] == "schedule"

    published = client.post(
        f"/api/v1/workflows/{workflow['id']}/publish", headers=headers
    )
    assert published.status_code == 200, published.text

    first = workflow_service.run_scheduled_workflows(db_session)
    db_session.commit()
    assert first >= 1

    second = workflow_service.run_scheduled_workflows(db_session)
    db_session.commit()
    assert second >= 1

    runs = client.get(f"/api/v1/workflows/{workflow['id']}/runs", headers=headers)
    assert runs.status_code == 200
    scheduled = [run for run in runs.json() if run["trigger"] == "schedule"]
    assert len(scheduled) == 1
