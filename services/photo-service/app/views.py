"""JSON views of photos (OpenAPI schemas Photo, PhotoForAdmin, PhotoContent; photo-service design 4.1).

USER view (the selected user): id, name, contentType, sizeBytes, uploadedAt, selectedUserId, likedByMe.
ADMIN view (the uploader): the same fields without likedByMe, plus uploadedByUserId and likeCount.
The content is never part of a view; it is returned only by the content endpoint.
"""

from __future__ import annotations

from typing import Any

from app.auth import Role
from app.repository import PhotoView


def view_for_role(role: Role, view: PhotoView) -> dict[str, Any]:
    """The Photo representation for the caller's role (used by lists and single-photo reads)."""
    if role is Role.ADMIN:
        return admin_view(view)
    return user_view(view)


def user_view(view: PhotoView) -> dict[str, Any]:
    photo = view.photo
    return {
        "id": photo.id,
        "name": photo.name,
        "contentType": str(photo.content_type),
        "sizeBytes": photo.size_bytes,
        "uploadedAt": photo.uploaded_at,
        "selectedUserId": photo.selected_user_id,
        "likedByMe": view.liked_by_me,
    }


def admin_view(view: PhotoView) -> dict[str, Any]:
    photo = view.photo
    return {
        "id": photo.id,
        "name": photo.name,
        "contentType": str(photo.content_type),
        "sizeBytes": photo.size_bytes,
        "uploadedAt": photo.uploaded_at,
        "selectedUserId": photo.selected_user_id,
        "uploadedByUserId": photo.uploaded_by_user_id,
        "likeCount": view.like_count,
    }
