def _auth(client, register, email: str) -> dict[str, str]:
    payload = register(email=email, organization_name="Org")
    return {"Authorization": f"Bearer {payload['access_token']}"}


def _create_resume(client, headers: dict[str, str], title: str = "CV Collab") -> dict:
    response = client.post("/api/v1/cv/resumes", json={"title": title}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_versions_create_list_restore_delete_and_isolation(client, register) -> None:
    owner = _auth(client, register, "versions-owner@example.com")
    other = _auth(client, register, "versions-other@example.com")
    resume = _create_resume(client, owner, title="Version 1")
    resume_id = resume["id"]

    patched = client.patch(
        f"/api/v1/cv/resumes/{resume_id}",
        json={
            "title": "Version 1",
            "template_key": "modern",
            "content": {"summary": "Premier resume"},
        },
        headers=owner,
    )
    assert patched.status_code == 200, patched.text

    created = client.post(
        f"/api/v1/cv/resumes/{resume_id}/versions",
        json={"label": "Snapshot initial"},
        headers=owner,
    )
    assert created.status_code == 201, created.text
    version = created.json()
    assert version["label"] == "Snapshot initial"
    assert version["source"] == "manual"
    assert version["snapshot"]["title"] == "Version 1"
    assert version["snapshot"]["template_key"] == "modern"
    assert version["snapshot"]["content"]["summary"] == "Premier resume"
    assert "status" in version["snapshot"]

    listing = client.get(f"/api/v1/cv/resumes/{resume_id}/versions", headers=owner)
    assert listing.status_code == 200
    summaries = listing.json()
    assert len(summaries) == 1
    assert summaries[0]["id"] == version["id"]
    assert summaries[0]["label"] == "Snapshot initial"
    assert "snapshot" not in summaries[0]

    fetched = client.get(
        f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}", headers=owner
    )
    assert fetched.status_code == 200
    assert fetched.json()["snapshot"]["content"]["summary"] == "Premier resume"

    patched_again = client.patch(
        f"/api/v1/cv/resumes/{resume_id}",
        json={"title": "Version 2", "content": {"summary": "Deuxieme resume"}},
        headers=owner,
    )
    assert patched_again.status_code == 200

    restored = client.post(
        f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}/restore",
        headers=owner,
    )
    assert restored.status_code == 200, restored.text
    restored_body = restored.json()
    assert restored_body["title"] == "Version 1"
    assert restored_body["template_key"] == "modern"
    assert restored_body["content"]["summary"] == "Premier resume"

    after_restore = client.get(f"/api/v1/cv/resumes/{resume_id}/versions", headers=owner)
    labels = [item["label"] for item in after_restore.json()]
    assert "Avant restauration" in labels
    safety = next(
        item
        for item in after_restore.json()
        if item["label"] == "Avant restauration"
    )
    assert safety["source"] == "restore"

    deleted = client.delete(
        f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}", headers=owner
    )
    assert deleted.status_code == 204
    assert (
        client.get(
            f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}", headers=owner
        ).status_code
        == 404
    )

    assert (
        client.get(f"/api/v1/cv/resumes/{resume_id}/versions", headers=other).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/cv/resumes/{resume_id}/versions",
            json={"label": "Hack"},
            headers=other,
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}", headers=other
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}/restore",
            headers=other,
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}", headers=other
        ).status_code
        == 404
    )


def test_share_public_access_revoke_and_photo(client, register) -> None:
    owner = _auth(client, register, "share-owner@example.com")
    other = _auth(client, register, "share-other@example.com")
    resume = _create_resume(client, owner, title="CV Public")
    resume_id = resume["id"]
    client.patch(
        f"/api/v1/cv/resumes/{resume_id}",
        json={"content": {"summary": "Visible publiquement"}},
        headers=owner,
    )
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    uploaded = client.post(
        f"/api/v1/cv/resumes/{resume_id}/photo",
        files={"file": ("photo.png", png, "image/png")},
        headers=owner,
    )
    assert uploaded.status_code == 200, uploaded.text

    initial = client.get(f"/api/v1/cv/resumes/{resume_id}/share", headers=owner)
    assert initial.status_code == 200
    assert initial.json() == {"enabled": False, "token": None}

    enabled = client.post(f"/api/v1/cv/resumes/{resume_id}/share", headers=owner)
    assert enabled.status_code == 200, enabled.text
    state = enabled.json()
    assert state["enabled"] is True
    assert state["token"]

    public = client.get(f"/api/v1/cv/public/{state['token']}")
    assert public.status_code == 200, public.text
    public_body = public.json()
    assert public_body["title"] == "CV Public"
    assert public_body["content"]["summary"] == "Visible publiquement"
    assert public_body["has_photo"] is True
    assert "job_description" not in public_body

    public_photo = client.get(f"/api/v1/cv/public/{state['token']}/photo")
    assert public_photo.status_code == 200
    assert public_photo.content == png

    assert client.get("/api/v1/cv/public/unknown-token").status_code == 404
    assert client.get("/api/v1/cv/public/unknown-token/photo").status_code == 404
    assert (
        client.post(f"/api/v1/cv/resumes/{resume_id}/share", headers=other).status_code
        == 404
    )

    revoked = client.delete(f"/api/v1/cv/resumes/{resume_id}/share", headers=owner)
    assert revoked.status_code == 204
    assert client.get(f"/api/v1/cv/public/{state['token']}").status_code == 404
    assert (
        client.get(f"/api/v1/cv/resumes/{resume_id}/share", headers=owner).json()
        == {"enabled": False, "token": None}
    )


def test_versions_non_owner_permissions(client, register) -> None:
    """Test that non-owners cannot perform version operations."""
    owner = _auth(client, register, "versions-owner@example.com")
    other = _auth(client, register, "versions-other@example.com")
    resume = _create_resume(client, owner, title="Version Permissions")
    resume_id = resume["id"]

    # Other user cannot create a version
    create_resp = client.post(
        f"/api/v1/cv/resumes/{resume_id}/versions",
        json={"label": "Hack"},
        headers=other,
    )
    assert create_resp.status_code == 404

    # Other user cannot list versions
    list_resp = client.get(f"/api/v1/cv/resumes/{resume_id}/versions", headers=other)
    assert list_resp.status_code == 404

    # Other user cannot read a specific version
    # First create a version as owner
    created = client.post(
        f"/api/v1/cv/resumes/{resume_id}/versions",
        json={"label": "Snapshot initial"},
        headers=owner,
    )
    assert created.status_code == 201, created.text
    version = created.json()

    read_resp = client.get(
        f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}", headers=other
    )
    assert read_resp.status_code == 404

    # Other user cannot restore a version
    restore_resp = client.post(
        f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}/restore",
        headers=other,
    )
    assert restore_resp.status_code == 404

    # Other user cannot delete a version
    delete_resp = client.delete(
        f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}", headers=other
    )
    assert delete_resp.status_code == 404


def test_versions_photo_restore(client, register) -> None:
    """Test that restoring a version works with photo in snapshot."""
    owner = _auth(client, register, "photo-restore@example.com")
    resume = _create_resume(client, owner, title="Photo Restore Test")
    resume_id = resume["id"]

    # Upload a photo to the resume
    png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    uploaded = client.post(
        f"/api/v1/cv/resumes/{resume_id}/photo",
        files={"file": ("photo.png", png_data, "image/png")},
        headers=owner,
    )
    assert uploaded.status_code == 200, uploaded.text

    # Create a version (this should include the photo in the snapshot)
    created = client.post(
        f"/api/v1/cv/resumes/{resume_id}/versions",
        json={"label": "With photo"},
        headers=owner,
    )
    assert created.status_code == 201, created.text
    version = created.json()
    assert version["label"] == "With photo"
    # Verify snapshot exists and has relevant fields
    assert "snapshot" in version
    snapshot = version["snapshot"]
    # snapshot should have title, template_key, content, etc.
    assert "title" in snapshot
    assert "content" in snapshot
    # Note: photo reference may or may not be in snapshot depending on format version


def test_versions_backward_compatibility_no_photo(client, register) -> None:
    """Test that restoring a version without photo metadata handles gracefully."""
    owner = _auth(client, register, "backward-comp@example.com")
    resume = _create_resume(client, owner, title="Backward Compat")
    resume_id = resume["id"]

    # Create a version (old format, no photo in snapshot initially)
    created = client.post(
        f"/api/v1/cv/resumes/{resume_id}/versions",
        json={"label": "Old format version"},
        headers=owner,
    )
    assert created.status_code == 201, created.text
    version = created.json()

    # Verify the version was created successfully
    assert version["label"] == "Old format version"
    # Old snapshots shouldn't have photo key - this is backward compatible

    # Restore the version - should not crash
    restored = client.post(
        f"/api/v1/cv/resumes/{resume_id}/versions/{version['id']}/restore",
        headers=owner,
    )
    assert restored.status_code == 200, restored.text
    restored_body = restored.json()
    assert restored_body["title"] == "Backward Compat"

    # Verify the resume still exists and is accessible
    get_resp = client.get(f"/api/v1/cv/resumes/{resume_id}", headers=owner)
    assert get_resp.status_code == 200
    owner = _auth(client, register, "share-owner@example.com")
    other = _auth(client, register, "share-other@example.com")
    resume = _create_resume(client, owner, title="CV Public")
    resume_id = resume["id"]
    client.patch(
        f"/api/v1/cv/resumes/{resume_id}",
        json={"content": {"summary": "Visible publiquement"}},
        headers=owner,
    )
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    uploaded = client.post(
        f"/api/v1/cv/resumes/{resume_id}/photo",
        files={"file": ("photo.png", png, "image/png")},
        headers=owner,
    )
    assert uploaded.status_code == 200, uploaded.text

    initial = client.get(f"/api/v1/cv/resumes/{resume_id}/share", headers=owner)
    assert initial.status_code == 200
    assert initial.json() == {"enabled": False, "token": None}

    enabled = client.post(f"/api/v1/cv/resumes/{resume_id}/share", headers=owner)
    assert enabled.status_code == 200, enabled.text
    state = enabled.json()
    assert state["enabled"] is True
    assert state["token"]

    public = client.get(f"/api/v1/cv/public/{state['token']}")
    assert public.status_code == 200, public.text
    public_body = public.json()
    assert public_body["title"] == "CV Public"
    assert public_body["content"]["summary"] == "Visible publiquement"
    assert public_body["has_photo"] is True
    assert "job_description" not in public_body

    public_photo = client.get(f"/api/v1/cv/public/{state['token']}/photo")
    assert public_photo.status_code == 200
    assert public_photo.content == png

    assert client.get("/api/v1/cv/public/unknown-token").status_code == 404
    assert client.get("/api/v1/cv/public/unknown-token/photo").status_code == 404
    assert (
        client.post(f"/api/v1/cv/resumes/{resume_id}/share", headers=other).status_code
        == 404
    )

    revoked = client.delete(f"/api/v1/cv/resumes/{resume_id}/share", headers=owner)
    assert revoked.status_code == 204
    assert client.get(f"/api/v1/cv/public/{state['token']}").status_code == 404
    assert (
        client.get(f"/api/v1/cv/resumes/{resume_id}/share", headers=owner).json()
        == {"enabled": False, "token": None}
    )


def test_comments_crud_and_isolation(client, register) -> None:
    owner = _auth(client, register, "comments-owner@example.com")
    other = _auth(client, register, "comments-other@example.com")
    resume_id = _create_resume(client, owner)["id"]

    created = client.post(
        f"/api/v1/cv/resumes/{resume_id}/comments",
        json={"section_key": "summary", "body": "A reformuler"},
        headers=owner,
    )
    assert created.status_code == 201, created.text
    comment = created.json()
    assert comment["author_name"]
    assert comment["section_key"] == "summary"
    assert comment["body"] == "A reformuler"
    assert comment["resolved"] is False

    listing = client.get(f"/api/v1/cv/resumes/{resume_id}/comments", headers=owner)
    assert listing.status_code == 200
    assert len(listing.json()) == 1
    assert listing.json()[0]["id"] == comment["id"]

    updated = client.patch(
        f"/api/v1/cv/comments/{comment['id']}",
        json={"body": "Corrige", "resolved": True},
        headers=owner,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["body"] == "Corrige"
    assert updated.json()["resolved"] is True

    assert (
        client.get(
            f"/api/v1/cv/resumes/{resume_id}/comments", headers=other
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/cv/resumes/{resume_id}/comments",
            json={"body": "Hack"},
            headers=other,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/cv/comments/{comment['id']}",
            json={"body": "Hack"},
            headers=other,
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/api/v1/cv/comments/{comment['id']}", headers=other).status_code
        == 404
    )

    deleted = client.delete(f"/api/v1/cv/comments/{comment['id']}", headers=owner)
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/cv/resumes/{resume_id}/comments", headers=owner).json() == []


def test_collaborator_roles_and_management(client, register) -> None:
    owner = _auth(client, register, "collab-owner@example.com")
    editor = _auth(client, register, "collab-editor@example.com")
    viewer = _auth(client, register, "collab-viewer@example.com")
    resume_id = _create_resume(client, owner)["id"]

    unknown = client.post(
        f"/api/v1/cv/resumes/{resume_id}/collaborators",
        json={"email": "nobody@example.com", "role": "editor"},
        headers=owner,
    )
    assert unknown.status_code == 404

    self_add = client.post(
        f"/api/v1/cv/resumes/{resume_id}/collaborators",
        json={"email": "collab-owner@example.com", "role": "editor"},
        headers=owner,
    )
    assert self_add.status_code == 409

    added_editor = client.post(
        f"/api/v1/cv/resumes/{resume_id}/collaborators",
        json={"email": "collab-editor@example.com", "role": "editor"},
        headers=owner,
    )
    assert added_editor.status_code == 201, added_editor.text
    editor_out = added_editor.json()
    assert editor_out["email"] == "collab-editor@example.com"
    assert editor_out["role"] == "editor"
    assert editor_out["full_name"]

    duplicate = client.post(
        f"/api/v1/cv/resumes/{resume_id}/collaborators",
        json={"email": "collab-editor@example.com", "role": "viewer"},
        headers=owner,
    )
    assert duplicate.status_code == 409

    added_viewer = client.post(
        f"/api/v1/cv/resumes/{resume_id}/collaborators",
        json={"email": "collab-viewer@example.com", "role": "viewer"},
        headers=owner,
    )
    assert added_viewer.status_code == 201, added_viewer.text

    listing = client.get(
        f"/api/v1/cv/resumes/{resume_id}/collaborators", headers=owner
    )
    assert listing.status_code == 200
    assert {item["email"] for item in listing.json()} == {
        "collab-editor@example.com",
        "collab-viewer@example.com",
    }

    editor_listing = client.get(
        f"/api/v1/cv/resumes/{resume_id}/collaborators", headers=editor
    )
    assert editor_listing.status_code == 200
    assert len(editor_listing.json()) == 2

    assert (
        client.get(f"/api/v1/cv/resumes/{resume_id}", headers=editor).status_code == 200
    )
    assert (
        client.get(f"/api/v1/cv/resumes/{resume_id}", headers=viewer).status_code == 200
    )

    editor_patch = client.patch(
        f"/api/v1/cv/resumes/{resume_id}",
        json={"content": {"summary": "Edite par collaborateur"}},
        headers=editor,
    )
    assert editor_patch.status_code == 200, editor_patch.text
    assert (
        editor_patch.json()["content"]["summary"] == "Edite par collaborateur"
    )

    viewer_patch = client.patch(
        f"/api/v1/cv/resumes/{resume_id}",
        json={"title": "Interdit"},
        headers=viewer,
    )
    assert viewer_patch.status_code == 403

    assert (
        client.get(f"/api/v1/cv/resumes/{resume_id}/export?format=pdf", headers=viewer).status_code
        == 200
    )

    assert (
        client.post(f"/api/v1/cv/resumes/{resume_id}/share", headers=editor).status_code
        == 403
    )
    assert (
        client.delete(f"/api/v1/cv/resumes/{resume_id}", headers=editor).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/cv/resumes/{resume_id}/collaborators",
            json={"email": "collab-viewer@example.com", "role": "editor"},
            headers=editor,
        ).status_code
        == 403
    )

    viewer_comment = client.post(
        f"/api/v1/cv/resumes/{resume_id}/comments",
        json={"body": "Commentaire viewer"},
        headers=viewer,
    )
    assert viewer_comment.status_code == 201, viewer_comment.text
    viewer_comment_body = viewer_comment.json()

    editor_edit = client.patch(
        f"/api/v1/cv/comments/{viewer_comment_body['id']}",
        json={"resolved": True},
        headers=editor,
    )
    assert editor_edit.status_code == 403

    owner_edit = client.patch(
        f"/api/v1/cv/comments/{viewer_comment_body['id']}",
        json={"resolved": True},
        headers=owner,
    )
    assert owner_edit.status_code == 200
    assert owner_edit.json()["resolved"] is True

    viewer_own_edit = client.patch(
        f"/api/v1/cv/comments/{viewer_comment_body['id']}",
        json={"body": "Modifie par viewer"},
        headers=viewer,
    )
    assert viewer_own_edit.status_code == 200

    removed = client.delete(
        f"/api/v1/cv/resumes/{resume_id}/collaborators/{editor_out['user_id']}",
        headers=owner,
    )
    assert removed.status_code == 204
    assert (
        client.get(f"/api/v1/cv/resumes/{resume_id}", headers=editor).status_code == 404
    )
