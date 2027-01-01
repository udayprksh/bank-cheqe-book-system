"""Role and branch-scope rules, exercised through routes that exist only in tests."""

import pytest
from fastapi import Depends
from sqlalchemy import select

from app.api.deps import branch_scope, require_admin
from app.infrastructure.models import AuditEvent, Branch


@pytest.fixture(autouse=True)
def probe_routes(app):
    @app.get("/api/v1/probe/admin")
    def admin_only(_=Depends(require_admin)):
        return {}

    @app.get("/api/v1/probe/branch")
    def own_branch(branch_id: int = Depends(branch_scope)):
        return {"branch_id": branch_id}


def test_anonymous_is_refused(client):
    assert client.get("/api/v1/probe/admin").status_code == 401
    assert client.get("/api/v1/probe/branch").status_code == 401


def test_branch_user_cannot_use_admin_routes(client, sign_in, db):
    sign_in("branch1")

    assert client.get("/api/v1/probe/admin").status_code == 403
    denied = db.scalar(select(AuditEvent).where(AuditEvent.event_type == "ACCESS_DENIED"))
    assert denied.reason == "GET /api/v1/probe/admin"


def test_admin_cannot_use_branch_routes(client, sign_in):
    sign_in("admin")

    assert client.get("/api/v1/probe/branch").status_code == 403


@pytest.mark.parametrize(("username", "code"), [("branch1", "BR001"), ("branch2", "BR002")])
def test_branch_scope_comes_from_the_user_not_the_request(client, sign_in, db, username, code):
    sign_in(username)
    own = db.scalar(select(Branch.id).where(Branch.branch_code == code))

    response = client.get("/api/v1/probe/branch", params={"branch_id": own + 1})

    assert response.json() == {"branch_id": own}
