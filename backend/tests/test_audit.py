from app.application import audit, audit_history
from tests.test_dispatches import ADMIN, create, printed, receive, send  # noqa: F401  (fixture)
from tests.test_print_jobs import ACCOUNT, check, print_once, release, result
from tests.test_serials import print_ready

URL = "/api/v1/admin/audit"


def entries(client, **params):
    return client.get(URL, params=params).json()["entries"]


def actions(client, **params) -> list[str]:
    """Oldest first."""
    return [e["action"] for e in reversed(entries(client, **params))]


def test_a_request_can_be_traced_to_receipt(client, printed, sign_in):  # noqa: F811
    request = printed()
    dispatch = create(client, request).json()
    client.post(f"{ADMIN}/{dispatch['id']}/dispatch-slip/print-record")
    sent = send(client, dispatch).json()
    sign_in("branch1")
    receive(client, sent)
    client.post("/api/v1/auth/logout")
    sign_in("admin")

    trail = actions(client, search=request.request_no)

    assert trail == [
        "REQUEST_SUBMITTED",
        "REQUEST_REVIEW_STARTED",
        "REQUEST_APPROVED",
        "SERIALS_ALLOCATED",
        "PRINT_AUTHORIZATION_CONSUMED",
        "PRINT_OUTPUT_RELEASED",
        "PRINT_OUTCOME_RECORDED",
        "PRINT_VERIFIED",
        "DISPATCH_PREPARED",
        "DISPATCH_SLIP_PRINTED",
        "DISPATCHED",
        "RECEIPT_CONFIRMED",
    ]
    assert {"LOGIN", "LOGOUT"} <= set(actions(client))


def test_refused_print_once_and_exceptions_are_recorded(client, sign_in, db):
    request = print_ready(db)
    sign_in("admin")
    print_once(client, request)
    assert print_once(client, request).status_code == 409
    db.refresh(request)
    release(client, request)
    db.refresh(request)
    result(client, request, outcome="FAILED", sheets=0, remarks="Paper jam")

    found = {e["action"]: e for e in entries(client, search=request.request_no)}

    refused = found["PRINT_ONCE_REFUSED"]
    assert refused["module"] == "PRINT"
    assert "already used" in refused["remarks"]
    failed = found["PRINT_EXCEPTION"]
    assert failed["remarks"] == "Paper jam"
    assert "Serials: 101-125" in failed["details"]


def test_a_failed_verification_is_an_exception(client, sign_in, db):
    request = print_ready(db)
    sign_in("admin")
    print_once(client, request)
    db.refresh(request)
    release(client, request)
    db.refresh(request)
    result(client, request, sheets=9)
    db.refresh(request)
    check(client, request, outcome="FAIL", checklist={}, comments="Misaligned")

    assert "PRINT_EXCEPTION" in actions(client)


def test_search_and_columns(client, sign_in):
    sign_in("admin", "wrong-password")
    sign_in("admin")

    assert actions(client, search="login failed") == ["LOGIN_FAILED"]
    login = entries(client, search="auth")[0]
    assert (login["action"], login["module"]) == ("LOGIN", "AUTH")
    assert (login["user"], login["record_id"]) == ("admin", "admin")
    assert actions(client, search="Head Office") == ["LOGIN_FAILED", "LOGIN"]
    assert actions(client, search="%") == []


def test_no_account_number_or_request_data_is_shown(client, printed):  # noqa: F811
    printed()

    text = client.get(URL).text

    assert ACCOUNT not in text
    assert "Serial Test" not in text  # the customer name stored with the submission


def test_pages_continue_from_the_last_entry(client, sign_in, db, monkeypatch):
    monkeypatch.setattr(audit_history, "PAGE_SIZE", 2)
    for number in range(3):
        audit.record(db, "TEST_EVENT", entity_type="USER", reason=str(number))
    db.commit()
    sign_in("admin")

    first = client.get(URL, params={"search": "test event"}).json()
    rest = client.get(
        URL, params={"search": "test event", "before_id": first["entries"][-1]["id"]}
    ).json()

    assert (first["total"], first["has_more"]) == (3, True)
    assert [e["remarks"] for e in first["entries"] + rest["entries"]] == ["2", "1", "0"]
    assert rest["has_more"] is False


def test_only_admin_reads_and_nobody_writes(client, sign_in, app):
    assert client.get(URL).status_code == 401
    sign_in("branch1")
    assert client.get(URL).status_code == 403

    paths = app.openapi()["paths"]
    assert {path: set(ops) for path, ops in paths.items() if "audit" in path} == {URL: {"get"}}
