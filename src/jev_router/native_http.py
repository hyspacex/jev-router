"""Authenticated Starlette endpoints for the native control plane."""

from __future__ import annotations

import hmac
import inspect
import os

from pydantic import BaseModel, ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from .native import NativeError
from .native_types import EscalateRequest, FeedbackRequest, LaunchRequest, ReceiptRequest, TurnRequest


def authorized(request: Request) -> bool:
    token = os.environ.get(request.app.state.router.config.settings.admin_token_env, "")
    supplied = request.headers.get("x-router-admin-token", "")
    return bool(token and hmac.compare_digest(token.encode(), supplied.encode()))


def _endpoint(action: str, body_type: type[BaseModel] | None):
    async def endpoint(request: Request) -> JSONResponse:
        router = request.app.state.router
        if not authorized(request):
            return _error(401, "router_auth", "Native control credential required")
        service = router.native
        if service is None:
            return _error(404, "native_disabled", "Native orchestration is disabled")
        try:
            handler = getattr(service, action)
            result = handler(body_type.model_validate_json(await request.body())) if body_type else handler()
            if inspect.isawaitable(result):
                result = await result
            return JSONResponse(result)
        except ValidationError as exc:
            fields = [
                ".".join(str(p) for p in error["loc"]) or "body"
                for error in exc.errors(include_input=False, include_context=False, include_url=False)
            ]
            return _error(422, "invalid_native_request", "Invalid native request", fields=fields)
        except NativeError as exc:
            return _error(exc.status, exc.kind, str(exc))
    return endpoint


def _error(status: int, kind: str, message: str, **fields: object) -> JSONResponse:
    return JSONResponse({"error": {"type": kind, "message": message, **fields}}, status_code=status)


NATIVE_ROUTES = [
    Route(f"/router/native/{path}", _endpoint(action, model), methods=["POST" if model else "GET"])
    for path, action, model in (
        ("launch", "launch", LaunchRequest), ("receipt", "receipt", ReceiptRequest),
        ("turn", "plan_native_turn", TurnRequest), ("escalate", "escalate", EscalateRequest),
        ("feedback", "feedback", FeedbackRequest), ("status", "status", None),
    )
]
