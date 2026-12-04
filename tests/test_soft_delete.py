
def register_and_login(client, email: str, name: str) -> dict:
    # Register a user
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "name": name,
            "password": "TestPassword123",
        },
    )
    assert response.status_code == 201, response.text

    # Login and obtain JWT
    response = client.post(
        "/auth/login",
        data={
            "username": email,
            "password": "TestPassword123",
        },
    )
    assert response.status_code == 200, response.text

    token = response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


def create_note(client, headers: dict, title: str = "Test Note") -> int:
    response = client.post(
        "/notes",
        headers=headers,
        json={
            "title": title,
            "content": "Testing soft delete functionality",
            "is_pinned": False,
        },
    )

    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_soft_delete_moves_note_to_trash(client):
    headers = register_and_login(
        client, "user1@example.com", "User One"
    )
    note_id = create_note(client, headers)

    # Soft-delete the note
    response = client.delete(f"/notes/{note_id}", headers=headers)
    assert response.status_code == 204

    # It should disappear from active notes
    response = client.get("/notes", headers=headers)
    assert response.status_code == 200
    assert all(note["id"] != note_id for note in response.json())

    # Individual active-note lookup should return 404
    response = client.get(f"/notes/{note_id}", headers=headers)
    assert response.status_code == 404

    # It should appear in trash
    response = client.get("/notes/trash", headers=headers)
    assert response.status_code == 200

    trashed_note = next(
        note for note in response.json() if note["id"] == note_id
    )
    assert trashed_note["deleted_at"] is not None


def test_restore_note(client):
    headers = register_and_login(
        client, "restore@example.com", "Restore User"
    )
    note_id = create_note(client, headers)

    client.delete(f"/notes/{note_id}", headers=headers)

    response = client.post(
        f"/notes/{note_id}/restore",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == note_id

    # Restored note should appear in active notes
    response = client.get("/notes", headers=headers)
    assert any(note["id"] == note_id for note in response.json())

    # It should disappear from trash
    response = client.get("/notes/trash", headers=headers)
    assert all(note["id"] != note_id for note in response.json())


def test_restore_active_note_returns_409(client):
    headers = register_and_login(
        client, "active@example.com", "Active User"
    )
    note_id = create_note(client, headers)

    response = client.post(
        f"/notes/{note_id}/restore",
        headers=headers,
    )

    assert response.status_code == 409


def test_permanent_delete(client):
    headers = register_and_login(
        client, "permanent@example.com", "Permanent User"
    )
    note_id = create_note(client, headers)

    # Active notes cannot be permanently deleted
    response = client.delete(
        f"/notes/{note_id}/permanent",
        headers=headers,
    )
    assert response.status_code == 409

    # Move note to trash
    response = client.delete(f"/notes/{note_id}", headers=headers)
    assert response.status_code == 204

    # Permanently delete trashed note
    response = client.delete(
        f"/notes/{note_id}/permanent",
        headers=headers,
    )
    assert response.status_code == 204

    # Note should no longer exist
    response = client.get("/notes/trash", headers=headers)
    assert all(note["id"] != note_id for note in response.json())


def test_user_cannot_access_another_users_trashed_note(client):
    user_a = register_and_login(
        client, "owner@example.com", "Owner"
    )
    user_b = register_and_login(
        client, "other@example.com", "Other User"
    )

    note_id = create_note(client, user_a, "Private Note")

    # User A moves the note to trash
    response = client.delete(f"/notes/{note_id}", headers=user_a)
    assert response.status_code == 204

    # User B cannot access it
    response = client.get(
        f"/notes/{note_id}",
        headers=user_b,
    )
    assert response.status_code == 404

    # User B cannot restore it
    response = client.post(
        f"/notes/{note_id}/restore",
        headers=user_b,
    )
    assert response.status_code == 404

    # User B cannot permanently delete it
    response = client.delete(
        f"/notes/{note_id}/permanent",
        headers=user_b,
    )
    assert response.status_code == 404

    # User A should still see it in trash
    response = client.get("/notes/trash", headers=user_a)
    assert any(note["id"] == note_id for note in response.json())


def test_deleting_already_trashed_note_returns_404(client):
    headers = register_and_login(
        client, "doubledelete@example.com", "Double Delete"
    )
    note_id = create_note(client, headers)

    response = client.delete(f"/notes/{note_id}", headers=headers)
    assert response.status_code == 204

    # Deleting it again should return 404
    response = client.delete(f"/notes/{note_id}", headers=headers)
    assert response.status_code == 404


def test_empty_trash_only_deletes_current_users_trashed_notes(client):
    user_a = register_and_login(
        client, "trashowner@example.com", "Trash Owner"
    )
    user_b = register_and_login(
        client, "trashother@example.com", "Trash Other"
    )

    note_a = create_note(client, user_a, "User A Note")
    note_b = create_note(client, user_b, "User B Note")

    # Both users move their notes to trash
    client.delete(f"/notes/{note_a}", headers=user_a)
    client.delete(f"/notes/{note_b}", headers=user_b)

    # User A empties their trash
    response = client.delete("/notes/trash", headers=user_a)
    assert response.status_code == 204

    # User A's trash should be empty
    response = client.get("/notes/trash", headers=user_a)
    assert response.json() == []

    # User B's trashed note must remain
    response = client.get("/notes/trash", headers=user_b)
    assert any(note["id"] == note_b for note in response.json())
