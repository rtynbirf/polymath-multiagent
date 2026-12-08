"""Production WSGI composition for the authenticated USE HumanChoice service.

Run with:
  gunicorn --workers 1 --threads 4 --bind 0.0.0.0:8080 use.review_service:app

All durable stores must live on persistent storage. TLS is terminated by the
deployment reverse proxy; never expose this HTTP listener directly to the
public network.
"""
from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path
from .singulyar_review import build_human_review_app


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"required environment variable {name} is missing")
    return value


def build_from_environment():
    discipline_path = Path(_required("USE_DISCIPLINE_PATH")).resolve()
    nemoy_path = Path(_required("USE_NEMOY_PATH")).resolve()
    if not (discipline_path / "thinking_engine" / "model.py").is_file():
        raise RuntimeError("USE_DISCIPLINE_PATH does not contain thinking_engine/model.py")
    if not (nemoy_path / "nemoy_witness.py").is_file() or not (nemoy_path / "branch_reconciliation.py").is_file():
        raise RuntimeError("USE_NEMOY_PATH does not contain the Nemoy peer modules")

    # Peer implementations remain authoritative and are imported in-place.
    for peer_path in (str(discipline_path), str(nemoy_path)):
        if peer_path not in sys.path:
            sys.path.insert(0, peer_path)

    from thinking_engine.model import ThinkingModel
    from thinking_engine.store import EventStore

    discipline_db = Path(_required("USE_DISCIPLINE_DB")).resolve()
    nemoy_ledger = Path(_required("USE_NEMOY_LEDGER")).resolve()
    review_db = Path(_required("USE_REVIEW_DB")).resolve()
    singulyar_url = _required("SINGULYAR_BASE_URL").rstrip("/")
    if not singulyar_url.startswith("https://"):
        raise RuntimeError("SINGULYAR_BASE_URL must use HTTPS")

    for path in (discipline_db, nemoy_ledger, review_db):
        path.parent.mkdir(parents=True, exist_ok=True)

    # Nemoy's upstream writer uses its module-level path. Point that existing
    # writer at persistent deployment storage; do not replace its chain logic.
    nemoy_module = importlib.import_module("nemoy_witness")
    nemoy_module.LEDGER_PATH = nemoy_ledger

    store = EventStore(discipline_db)
    verification = store.verify()
    if not verification.get("ok"):
        store.close()
        raise RuntimeError(f"Discipline EventStore integrity check failed: {verification}")
    model = ThinkingModel(store)

    application = build_human_review_app(
        database=str(review_db),
        singulyar_base_url=singulyar_url,
        thinking_model=model,
    )
    return HealthCheckedWSGI(application, discipline_store=store)


class HealthCheckedWSGI:
    def __init__(self, application, *, discipline_store):
        self.application = application
        self.discipline_store = discipline_store

    def __call__(self, environ, start_response):
        if environ.get("PATH_INFO") == "/healthz" and environ.get("REQUEST_METHOD", "GET").upper() == "GET":
            verification = self.discipline_store.verify()
            ok = bool(verification.get("ok"))
            status = "200 OK" if ok else "503 Service Unavailable"
            body = json.dumps({
                "status": "ready" if ok else "degraded",
                "discipline_event_store": verification,
            }, sort_keys=True).encode("utf-8")
            start_response(status, [
                ("Content-Type", "application/json"),
                ("Content-Length", str(len(body))),
                ("Cache-Control", "no-store"),
            ])
            return [body]
        return self.application(environ, start_response)


def create_app():
    app = build_from_environment()
    return app


# Gunicorn imports this symbol. Fail fast at boot if peer checkouts, persistent
# paths, HTTPS Singulyar URL or the Discipline ledger are not configured.
app = create_app()
