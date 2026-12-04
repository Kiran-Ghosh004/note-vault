
# Soft Delete for Notes

## 1. Design Decisions

Soft deletion is implemented using a nullable `deleted_at` column in the `notes` table.

- `deleted_at = NULL` means the note is active.
- `deleted_at` containing a timestamp means the note is in trash.
- Deleting a note updates `deleted_at` instead of physically removing the record.
- Restoring a note sets `deleted_at` back to NULL.
- Permanent deletion physically removes a trashed note.

The `deleted_at` column is nullable and indexed to support efficient filtering. The database schema is updated through an Alembic migration.

## 2. API Behaviour

Normal note listing, retrieval and updating operate only on active notes.

The trash endpoint returns only the current user's deleted notes, ordered by deletion time in descending order.

Users can restore individual notes, permanently delete individual trashed notes, or empty their trash.

Ownership is enforced in the service layer by filtering queries using both the note ID and the authenticated user's ID.

## 3. Relationship Leakage

The `User.notes` and `Tag.notes` ORM relationships can still include soft-deleted notes because soft deletion does not physically remove records or automatically filter relationship collections.

This can cause deleted notes to appear if these relationships are accessed directly.

Currently, the note service uses explicit `deleted_at IS NULL` filters for active-note queries and `deleted_at IS NOT NULL` filters for trash queries. API endpoints do not expose unfiltered relationship collections.

Any future endpoint that accesses `User.notes` or `Tag.notes` directly must account for soft-deleted records.

## 4. Testing

Automated tests use a separate MySQL database named `notes_test`.

The test suite verifies soft deletion, active-note filtering, trash listing, restoration, permanent deletion, conflict responses, ownership isolation and emptying trash.

The test database connection is validated before tests run to prevent accidental execution against the development database.
