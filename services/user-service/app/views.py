"""Response shapes for user records (OpenAPI: UserView and AdminUserView).

The password and its hash are never part of any view (BR-8). The self view omits the
failed-login counter and the creation date (BR-25). The admin view adds them.
"""

from __future__ import annotations

from typing import Any

from app.repository import UserRecord


def self_view(user: UserRecord) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "dateOfBirth": user.date_of_birth,
        "phoneNumber": user.phone_number,
        "role": user.role,
        "accountStatus": user.account_status,
    }


def admin_view(user: UserRecord) -> dict[str, Any]:
    view = self_view(user)
    view["failedLoginAttempts"] = user.failed_login_attempts
    view["createdAt"] = user.created_at
    return view


def deleted_view(user_id: str) -> dict[str, Any]:
    """Body of a successful DELETE (OpenAPI DeletedResult, owner decision Q7): 200 with a JSON body."""
    return {"id": user_id, "deleted": True}


def view_for_caller(caller_role: str, user: UserRecord) -> dict[str, Any]:
    """The admin view for an ADMIN caller, the self view for anyone else."""
    return admin_view(user) if caller_role == "ADMIN" else self_view(user)
