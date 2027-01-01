"""Every error leaves the API as {"error": {"code", "message", "request_id"}}."""

from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.api import free_text


def error_response(
    request: Request, status: int, message: str, details: list | None = None
) -> JSONResponse:
    error = {
        "code": HTTPStatus(status).name,
        "message": message,
        "request_id": getattr(request.state, "request_id", None),
    }
    if details is not None:
        error["details"] = details
    return JSONResponse({"error": error}, status_code=status)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        response = error_response(request, exc.status_code, str(exc.detail))
        response.headers.update(exc.headers or {})
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Submitted values are deliberately not echoed back.
        details = [{"field": list(e["loc"]), "message": e["msg"]} for e in exc.errors()]
        # This one is the user's to correct, so say what it is.
        if any(free_text.MESSAGE in d["message"] for d in details):
            return error_response(request, 422, free_text.MESSAGE, details)
        return error_response(request, 422, "Request validation failed", details)
