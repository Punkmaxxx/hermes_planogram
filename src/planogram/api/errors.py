"""RFC 9457 rendering for the whole error hierarchy."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ..errors import PlanogramError


def _problem(exc: PlanogramError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status,
        media_type="application/problem+json",
        content={
            "type": f"https://planogram.local/errors/{exc.code.lower()}",
            "title": exc.code.replace("_", " ").title(),
            "status": exc.status,
            "code": exc.code,
            "detail": exc.detail,
            **exc.ctx,
        },
    )


def install(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            media_type="application/problem+json",
            content=jsonable_encoder({
                "type": "https://planogram.local/errors/validation_error",
                "title": "Validation Error",
                "status": 422,
                "code": "validation_error",
                "detail": "request body failed validation",
                "errors": exc.errors(),
            }),
        )

    @app.exception_handler(PlanogramError)
    async def _handle(_: Request, exc: PlanogramError) -> JSONResponse:
        return _problem(exc)
