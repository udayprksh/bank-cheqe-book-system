def test_unknown_route_uses_standard_error(client):
    response = client.get("/api/v1/nope", headers={"X-Request-ID": "abc-123"})

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "NOT_FOUND", "message": "Not Found", "request_id": "abc-123"}
    }


def test_unsafe_request_id_is_replaced(client):
    response = client.get("/api/v1/health", headers={"X-Request-ID": "bad id\t<x>"})

    assert response.headers["X-Request-ID"] != "bad id\t<x>"


def test_unhandled_error_hides_detail(app, client):
    @app.get("/boom")
    def boom():
        raise RuntimeError("secret internal detail")

    response = client.get("/boom")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "secret" not in response.text


def test_validation_error_does_not_echo_input(app, client):
    @app.get("/number")
    def number(value: int):
        return value

    response = client.get("/number", params={"value": "1112345678901x"})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == ["query", "value"]
    assert "1112345678901x" not in response.text
