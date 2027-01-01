from fastapi import Depends, FastAPI

from app.api import (
    admin,
    audit,
    auth,
    branch,
    dispatches,
    health,
    print_jobs,
    printing,
    serials,
)
from app.api.deps import require_app_header
from app.api.errors import register_error_handlers
from app.api.middleware import register_request_logging
from app.config import get_settings
from app.infrastructure.logging import configure_logging


def create_app() -> FastAPI:
    configure_logging(get_settings().log_level)
    app = FastAPI(
        title="Bank Cheque Book Request & Central Printing System",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        dependencies=[Depends(require_app_header)],
    )
    register_request_logging(app)
    register_error_handlers(app)
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(branch.router, prefix="/api/v1")
    app.include_router(admin.router, prefix="/api/v1")
    app.include_router(serials.router, prefix="/api/v1")
    app.include_router(printing.router, prefix="/api/v1")
    app.include_router(print_jobs.router, prefix="/api/v1")
    app.include_router(dispatches.admin_router, prefix="/api/v1")
    app.include_router(dispatches.branch_router, prefix="/api/v1")
    app.include_router(audit.router, prefix="/api/v1")
    return app


app = create_app()
