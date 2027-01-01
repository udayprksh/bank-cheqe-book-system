import logging
import re
import time
import uuid

from fastapi import FastAPI, Request, Response

from app.api.errors import error_response

logger = logging.getLogger("app.request")

SAFE_REQUEST_ID = re.compile(r"[A-Za-z0-9-]{1,64}")


def register_request_logging(app: FastAPI) -> None:
    @app.middleware("http")
    async def log_request(request: Request, call_next) -> Response:
        supplied = request.headers.get("X-Request-ID", "")
        request_id = supplied if SAFE_REQUEST_ID.fullmatch(supplied) else uuid.uuid4().hex
        request.state.request_id = request_id
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("unhandled error request_id=%s", request_id)
            response = error_response(request, 500, "An unexpected error occurred")
        response.headers["X-Request-ID"] = request_id
        # Path only: query strings can carry personal data.
        logger.info(
            "%s %s %s %.1fms request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            (time.perf_counter() - started) * 1000,
            request_id,
        )
        return response
