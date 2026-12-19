"""Durable human review-choice ingress (USE-054).

The human decision point H of the semantic-core device: a human owner reviews
one content-addressed review package and submits a choice — APPROVE, REJECT,
EDIT, DEFER, ESCALATE, COMMENT or REOPEN — as a ``singulyar.review.choice/1``
envelope. The device supports the disciplined human choice and never
appropriates human will (edinyy-svod Constitution 4.3).

Hard rules enforced here:

1. **Authenticate first; bind the actor from the session only.** The actor is
   derived from the authenticated host session (SignedSessionAuthenticator or
   any object exposing ``authenticate(headers)``). A client-supplied ``actor``
   field is rejected before any state is read. A missing or broken
   authenticator fails closed: nothing is ever accepted unauthenticated.
2. **Write-ahead durability.** Every accepted decision is committed to SQLite
   (WAL journal, ``synchronous=FULL``) BEFORE the call returns and before any
   downstream effect is attempted. A crash after commit can only leave a
   ``PENDING_D_SYNC`` receipt that ``retry_pending_d_sync()`` replays; it can
   never lose or silently duplicate a human decision.
3. **Idempotency without derived receipts.** Submissions are keyed by the
   canonical choice identity (package SHA-256, revision, action) inside one
   ``BEGIN IMMEDIATE`` transaction. An exact byte-replay returns the stored
   receipt; the same identity with changed bytes conflicts; neither writes a
   derived receipt row.
4. **One terminal choice per revision.** APPROVE/REJECT/EDIT close the package
   revision; a second terminal choice for the same revision conflicts instead
   of overwriting the first human decision. REOPEN is the explicit, auditable
   way to continue work (it bumps the revision).
5. **EDIT text lives in the CAS, not the ledger.** Edited bytes are persisted
   into the ContentAddressedStore before the receipt commit, so a committed
   receipt never references a missing artifact.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .blobstore import ContentAddressedStore
from .core import canonical
from .ingress import IngressError, IngressMetrics
from .transport import make_cloudevent, validate_cloudevent

CHOICE_SCHEMA = "singulyar.review.choice/1"

# The human choice vocabulary. TERMINAL_ACTIONS close one package revision;
# REOPEN is the only way back onto a decided revision and bumps the revision.
ALLOWED_ACTIONS: tuple[str, ...] = (
    "APPROVE",
    "REJECT",
    "EDIT",
    "DEFER",
    "ESCALATE",
    "COMMENT",
    "REOPEN",
)
TERMINAL_ACTIONS: tuple[str, ...] = ("APPROVE", "REJECT", "EDIT")

# Write-ahead discipline-sync markers stored on every receipt.
D_SYNC_PENDING = "PENDING_D_SYNC"
D_SYNC_SYNCED = "SYNCED"
D_SYNC_NOT_CONFIGURED = "NOT_CONFIGURED"

REVIEW_DECISION_EVENT_TYPE = "use.review.decision"
REVIEW_DECISION_SOURCE = "urn:use:review-decision-ingress"

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_DEFAULT_MAX_BODY_BYTES = 262_144
_DEFAULT_MAX_NOTE_CHARS = 2000


class ReviewChoiceError(Exception):
    """Wire-level review-choice failure carrying HTTP-style status/code/message."""

    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message
        super().__init__(message)


def _validate_package_sha(value: Any) -> str:
    if not isinstance(value, str) or not _HEX64.fullmatch(value):
        raise ReviewChoiceError(
            422, "PACKAGE_SHA_INVALID", "package_sha256 must be 64 lowercase hex characters"
        )
    return value


def _validate_revision(value: Any) -> int:
    # bool is an int subclass; a revision must be a real integer.
    if type(value) is not int or value < 1:
        raise ReviewChoiceError(422, "FIELD_INVALID", "revision must be a positive integer")
    return value


def _validate_note(value: Any, max_note_chars: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ReviewChoiceError(422, "FIELD_INVALID", "note must be a non-empty string or null")
    if len(value) > max_note_chars:
        raise ReviewChoiceError(422, "FIELD_INVALID", f"note exceeds {max_note_chars} characters")
    return value


@dataclass(frozen=True)
class ReviewChoice:
    """One validated human choice over one review-package revision.

    ``actor`` is never part of the wire envelope: it is supplied by the
    authenticated session at the ingress boundary and rejected as client
    text. ``note`` is free human context, deliberately excluded from the
    identity; two submissions with the same identity but different bytes
    still conflict through the payload hash, so a note can never silently
    rewrite a recorded decision.
    """

    package_sha256: str
    revision: int
    action: str
    actor: str
    note: str | None = None

    IDENTITY_FIELDS = ("schema", "package_sha256", "revision", "action")
    WIRE_FIELDS = IDENTITY_FIELDS + ("note",)

    @classmethod
    def from_dict(
        cls,
        data: Any,
        *,
        actor: str,
        max_note_chars: int = _DEFAULT_MAX_NOTE_CHARS,
    ) -> ReviewChoice:
        """Validate a client envelope and bind the session-derived actor."""
        if not isinstance(data, dict):
            raise ReviewChoiceError(422, "INVALID_ENVELOPE", "review choice must be a JSON object")
        if not isinstance(actor, str) or not actor:
            raise ReviewChoiceError(500, "ACTOR_UNBOUND", "submitting session carries no actor identity")
        unknown = sorted(set(data) - set(cls.WIRE_FIELDS))
        if unknown:
            # ``actor`` and ``edited_text`` are deliberately absent from the
            # wire schema: the actor comes from the session, edited text
            # travels as bytes through the CAS — never as schema-visible
            # client text.
            raise ReviewChoiceError(
                422,
                "UNKNOWN_FIELD",
                "fields not accepted by singulyar.review.choice/1: " + ", ".join(unknown),
            )
        missing = [key for key in cls.IDENTITY_FIELDS if key not in data]
        if missing:
            raise ReviewChoiceError(422, "MISSING_FIELDS", "missing fields: " + ", ".join(missing))
        if data["schema"] != CHOICE_SCHEMA:
            raise ReviewChoiceError(422, "SCHEMA_UNSUPPORTED", "unsupported review choice schema")
        action = data["action"]
        if not isinstance(action, str) or action not in ALLOWED_ACTIONS:
            raise ReviewChoiceError(
                422,
                "ACTION_UNSUPPORTED",
                "action must be one of: " + ", ".join(ALLOWED_ACTIONS),
            )
        return cls(
            package_sha256=_validate_package_sha(data["package_sha256"]),
            revision=_validate_revision(data["revision"]),
            action=action,
            actor=actor,
            note=_validate_note(data.get("note"), max_note_chars),
        )

    def wire_dict(self) -> dict:
        """The client-facing envelope: exactly what the JSON schema validates."""
        return {
            "schema": CHOICE_SCHEMA,
            "package_sha256": self.package_sha256,
            "revision": self.revision,
            "action": self.action,
            "note": self.note,
        }

    def identity_dict(self) -> dict:
        """Canonical idempotency identity; free-text ``note`` is excluded."""
        return {
            "schema": CHOICE_SCHEMA,
            "package_sha256": self.package_sha256,
            "revision": self.revision,
            "action": self.action,
        }

    def is_terminal(self) -> bool:
        return self.action in TERMINAL_ACTIONS


@dataclass(frozen=True)
class ReviewDecisionReceipt:
    """Durable record of one accepted human decision; safe to re-emit.

    ``d_sync_status`` is the write-ahead discipline-sync marker: a receipt
    committed as ``PENDING_D_SYNC`` is already durable and is retried by
    ``ReviewDecisionIngress.retry_pending_d_sync()`` until the Discipline of
    Thinking gateway confirms the hand-off.
    """

    choice_id: str
    package_sha256: str
    revision: int
    action: str
    actor: str
    note: str | None
    edited_text_sha256: str | None
    discipline_ref: str | None
    d_sync_status: str
    payload_sha256: str
    identity_sha256: str
    received_at: float
    authorization_policy: str | None = None
    authorization_subject: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_stored(cls, data: dict) -> ReviewDecisionReceipt:
        allowed = set(cls.__dataclass_fields__)
        return cls(**{key: value for key, value in data.items() if key in allowed})


class ReviewPackageRegistry:
    """Durable registry of review packages addressed by SHA-256.

    A review package is one immutable reviewer-facing content snapshot (for
    example the source/evidence/context bundle assembled by the USE-052
    coordinator). Packages are identified only by their 64-hex lowercase
    SHA-256; the registry tracks the human-visible ``revision`` and the
    ``open``/``closed`` state. It shares the ingress SQLite database and its
    guards run on the caller's connection, so they participate in the same
    ``BEGIN IMMEDIATE`` transaction as receipt persistence.
    """

    def __init__(self, database: str | Path):
        self.database = str(database)
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS review_packages (
                    package_sha256 TEXT PRIMARY KEY,
                    revision INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    registered_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    terminal_choice_id TEXT
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS review_package_payloads (
                    package_sha256 TEXT PRIMARY KEY REFERENCES review_packages(package_sha256),
                    payload_json TEXT NOT NULL,
                    payload_sha256 TEXT NOT NULL
                )
                """
            )

    def _connect(self):
        db = sqlite3.connect(self.database, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA busy_timeout=30000")
        return db

    @staticmethod
    def validate_sha256(value: Any) -> str:
        if not isinstance(value, str) or not _HEX64.fullmatch(value):
            raise ReviewChoiceError(
                422, "PACKAGE_SHA_INVALID", "package_sha256 must be 64 lowercase hex characters"
            )
        return value

    def register(self, package_sha256: str, *, revision: int = 1) -> dict:
        """Register one review package; duplicates are rejected, never merged."""
        sha = self.validate_sha256(package_sha256)
        if type(revision) is not int or revision < 1:
            raise ReviewChoiceError(422, "FIELD_INVALID", "initial revision must be a positive integer")
        now = time.time()
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO review_packages"
                "(package_sha256,revision,status,registered_at,updated_at,terminal_choice_id)"
                " VALUES(?,?,?,?,?,NULL)",
                (sha, revision, "open", now, now),
            )
            db.commit()
        except sqlite3.IntegrityError:
            db.rollback()
            raise ReviewChoiceError(
                409, "PACKAGE_EXISTS", "review package is already registered"
            ) from None
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
        return {"package_sha256": sha, "revision": revision, "status": "open"}

    def register_package(self, package: dict) -> dict:
        """Atomically register and persist one immutable, canonical ReviewPackage."""
        from .review_package import ReviewPackage

        validated = ReviewPackage.from_dict(package).to_dict()
        payload_json = json.dumps(validated, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        payload_bytes = payload_json.encode("utf-8")
        sha = hashlib.sha256(payload_bytes).hexdigest()
        revision = validated["review_revision"]
        now = time.time()
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO review_packages"
                "(package_sha256,revision,status,registered_at,updated_at,terminal_choice_id)"
                " VALUES(?,?,?,?,?,NULL)",
                (sha, revision, "open", now, now),
            )
            db.execute(
                "INSERT INTO review_package_payloads(package_sha256,payload_json,payload_sha256) VALUES(?,?,?)",
                (sha, payload_json, sha),
            )
            db.commit()
        except sqlite3.IntegrityError:
            db.rollback()
            raise ReviewChoiceError(409, "PACKAGE_EXISTS", "review package is already registered") from None
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
        return {"package_sha256": sha, "revision": revision, "status": "open"}

    def get_package(self, package_sha256: str) -> dict | None:
        """Return a verified immutable package body addressed by its canonical hash."""
        sha = self.validate_sha256(package_sha256)
        db = self._connect()
        try:
            row = db.execute(
                "SELECT payload_json,payload_sha256 FROM review_package_payloads WHERE package_sha256=?",
                (sha,),
            ).fetchone()
            if row is None:
                return None
            raw = row["payload_json"].encode("utf-8")
            actual = hashlib.sha256(raw).hexdigest()
            if actual != sha or row["payload_sha256"] != sha:
                raise ReviewChoiceError(500, "PACKAGE_INTEGRITY_FAILED", "stored review package hash mismatch")
            from .review_package import ReviewPackage
            return ReviewPackage.from_dict(json.loads(raw.decode("utf-8"))).to_dict()
        finally:
            db.close()

    def authorize(self, package_sha256: str, user_id: str, *, now: float | None = None) -> dict:
        """Enforce the immutable package audience and expiry; hide denial vs absence."""
        package = self.get_package(package_sha256)
        if package is None:
            raise ReviewChoiceError(404, "REVIEW_NOT_FOUND", "review is unavailable")
        authorization = package.get("authorization")
        if (
            not isinstance(user_id, str)
            or not user_id
            or not isinstance(authorization, dict)
            or authorization.get("schema") != "singulyar.review.authorization/1"
            or user_id not in authorization.get("reviewer_subjects", [])
        ):
            raise ReviewChoiceError(404, "REVIEW_NOT_FOUND", "review is unavailable")
        expires_at = package.get("expires_at")
        if expires_at is not None:
            try:
                expiry = datetime.strptime(expires_at, "%Y-%m-%dT%H:%M:%SZ").replace(
                    tzinfo=timezone.utc
                ).timestamp()
            except (TypeError, ValueError):
                raise ReviewChoiceError(404, "REVIEW_NOT_FOUND", "review is unavailable") from None
            if expiry <= (time.time() if now is None else now):
                raise ReviewChoiceError(404, "REVIEW_NOT_FOUND", "review is unavailable")
        return package

    def find_package_by_review_id(self, review_id: str) -> tuple[str, dict]:
        """Resolve exactly one immutable package by review_id without exposing misses."""
        if not isinstance(review_id, str) or not review_id:
            raise ReviewChoiceError(404, "REVIEW_NOT_FOUND", "review is unavailable")
        db = self._connect()
        try:
            rows = db.execute(
                "SELECT package_sha256 FROM review_package_payloads ORDER BY package_sha256"
            ).fetchall()
        finally:
            db.close()
        matches = []
        for row in rows:
            package_sha = row["package_sha256"]
            package = self.get_package(package_sha)
            if package is not None and package.get("review_id") == review_id:
                matches.append((package_sha, package))
        if len(matches) != 1:
            raise ReviewChoiceError(404, "REVIEW_NOT_FOUND", "review is unavailable")
        return matches[0]

    def fetch(self, db: sqlite3.Connection, package_sha256: str) -> sqlite3.Row | None:
        return db.execute(
            "SELECT package_sha256,revision,status,registered_at,updated_at,terminal_choice_id"
            " FROM review_packages WHERE package_sha256=?",
            (self.validate_sha256(package_sha256),),
        ).fetchone()

    def assert_bound(self, db: sqlite3.Connection, package_sha256: str) -> sqlite3.Row:
        """Binding guard: a choice may reference only registered packages."""
        row = self.fetch(db, package_sha256)
        if row is None:
            raise ReviewChoiceError(
                404,
                "PACKAGE_UNKNOWN",
                "choice references a review package that is not registered; refusing to bind",
            )
        return row

    def apply_terminal(
        self,
        db: sqlite3.Connection,
        package_sha256: str,
        choice_id: str,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        now = (clock or time.time)()
        cursor = db.execute(
            "UPDATE review_packages SET status='closed', terminal_choice_id=?, updated_at=?"
            " WHERE package_sha256=? AND status='open'",
            (choice_id, now, self.validate_sha256(package_sha256)),
        )
        if cursor.rowcount != 1:
            raise ReviewChoiceError(409, "PACKAGE_STATE_CHANGED", "package is no longer open")

    def apply_reopen(
        self,
        db: sqlite3.Connection,
        package_sha256: str,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        now = (clock or time.time)()
        cursor = db.execute(
            "UPDATE review_packages SET revision=revision+1, status='open',"
            " terminal_choice_id=NULL, updated_at=?"
            " WHERE package_sha256=? AND status='closed'",
            (now, self.validate_sha256(package_sha256)),
        )
        if cursor.rowcount != 1:
            raise ReviewChoiceError(409, "REOPEN_NOT_ALLOWED", "only a closed package can be reopened")

    def state(self, package_sha256: str) -> dict | None:
        """Registry view for operators: revision and open/closed state."""
        db = self._connect()
        try:
            row = self.fetch(db, package_sha256)
        finally:
            db.close()
        if row is None:
            return None
        return {
            "package_sha256": row["package_sha256"],
            "revision": row["revision"],
            "status": row["status"],
        }


class ReviewDecisionIngress:
    """Authenticate-first, durable, idempotent ingress for human review choices.

    Composes the host session authenticator, the review-package registry, the
    shared CAS and the (optional) Discipline of Thinking gateway into one
    decision boundary. submit() performs, in order: session authentication
    (fail-closed, actor from the session), bounded-payload parse and schema
    validation, registry binding, BEGIN IMMEDIATE idempotency (exact replay /
    changed-payload conflict without derived rows), terminal-conflict and
    stale-revision guards, CAS-before-commit for EDIT text, write-ahead commit
    of the receipt, and only then the optional discipline forwarding whose
    failure is downgraded to a retryable PENDING_D_SYNC marker instead of
    losing the decision.
    """

    route = "/v1/review-decisions"

    def __init__(
        self,
        database: str | Path,
        session_authenticator: Any,
        registry: ReviewPackageRegistry,
        *,
        cas: ContentAddressedStore | None = None,
        discipline_gateway: Callable[[dict], dict] | None = None,
        max_body_bytes: int = _DEFAULT_MAX_BODY_BYTES,
        max_note_chars: int = _DEFAULT_MAX_NOTE_CHARS,
        clock: Callable[[], float] = time.time,
        on_event: Callable[[dict[str, Any]], None] | None = None,
    ):
        if not isinstance(registry, ReviewPackageRegistry):
            raise TypeError("registry must be a ReviewPackageRegistry")
        if max_body_bytes < 1 or max_note_chars < 1:
            raise ValueError("body and note limits must be positive")
        if not callable(clock):
            raise TypeError("clock must be callable")
        if discipline_gateway is not None and not callable(discipline_gateway):
            raise TypeError("discipline_gateway must be callable")
        self.database = str(database)
        self.session_authenticator = session_authenticator
        self.registry = registry
        self.cas = cas
        self.discipline_gateway = discipline_gateway
        self.max_body_bytes = int(max_body_bytes)
        self.max_note_chars = int(max_note_chars)
        self.clock = clock
        self.metrics = IngressMetrics(on_event)
        if Path(self.database).resolve() != Path(registry.database).resolve():
            raise ValueError("registry must be bound to the same SQLite database as the ingress")
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS review_receipts (
                    identity_sha256 TEXT PRIMARY KEY,
                    payload_sha256 TEXT NOT NULL,
                    choice_id TEXT NOT NULL UNIQUE,
                    package_sha256 TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    d_sync_status TEXT NOT NULL,
                    receipt_json BLOB NOT NULL,
                    received_at REAL NOT NULL
                )
                """
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_receipts_package"
                " ON review_receipts(package_sha256, revision)"
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS human_choice_receipts (
                    choice_id TEXT PRIMARY KEY,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    payload_sha256 TEXT NOT NULL,
                    review_id TEXT NOT NULL,
                    review_revision INTEGER NOT NULL,
                    run_id TEXT NOT NULL,
                    actor_ref TEXT NOT NULL,
                    event_json BLOB NOT NULL,
                    discipline_status TEXT NOT NULL,
                    discipline_ref TEXT,
                    nemoy_status TEXT NOT NULL,
                    nemoy_ref TEXT,
                    received_at REAL NOT NULL
                )
                """
            )

    def _connect(self):
        db = sqlite3.connect(self.database, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA busy_timeout=30000")
        return db

    def _record(self, event: str, **fields: Any) -> None:
        self.metrics.record(event, clock=self.clock, **fields)

    def _authenticate(self, headers: dict[str, str]) -> dict[str, Any]:
        """Verify the host session and derive the actor; fail closed on any doubt.

        The actor identity is a server-side fact. Whatever the client claims
        in the body is irrelevant: ReviewChoice.from_dict rejects client actor
        text before this method's result is even needed for binding.
        """
        authenticator = self.session_authenticator
        if authenticator is None or not callable(getattr(authenticator, "authenticate", None)):
            raise ReviewChoiceError(
                503, "AUTH_UNAVAILABLE", "no session authenticator configured; review choices fail closed"
            )
        try:
            session = authenticator.authenticate(headers)
        except IngressError as exc:
            raise ReviewChoiceError(exc.status, exc.code, exc.message) from None
        except Exception as exc:
            raise ReviewChoiceError(
                401, "AUTH_DENIED", f"host session authentication failed: {type(exc).__name__}"
            ) from exc
        user_id = session.get("user_id") if isinstance(session, dict) else None
        session_id = session.get("session_id") if isinstance(session, dict) else None
        if not isinstance(user_id, str) or not user_id:
            raise ReviewChoiceError(
                401, "AUTH_IDENTITY_MISSING", "authenticated session carries no user identity"
            )
        return {
            "session_id": session_id if isinstance(session_id, str) else "",
            "user_id": user_id,
            "actor": f"human:{user_id}",
        }

    def _parse_choice(self, body: bytes, actor: str) -> tuple[ReviewChoice, str, str]:
        try:
            envelope = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ReviewChoiceError(400, "JSON_INVALID", "body must be valid UTF-8 JSON") from None
        choice = ReviewChoice.from_dict(envelope, actor=actor, max_note_chars=self.max_note_chars)
        payload_sha256 = hashlib.sha256(body).hexdigest()
        identity_sha256 = hashlib.sha256(canonical(choice.identity_dict())).hexdigest()
        return choice, payload_sha256, identity_sha256

    def _assert_no_terminal(self, db: sqlite3.Connection, choice: ReviewChoice) -> None:
        """Terminal-conflict guard: one terminal choice per package revision."""
        if choice.action not in TERMINAL_ACTIONS:
            return
        placeholders = ",".join("?" for _ in TERMINAL_ACTIONS)
        row = db.execute(
            "SELECT choice_id FROM review_receipts"
            f" WHERE package_sha256=? AND revision=? AND action IN ({placeholders}) LIMIT 1",
            (choice.package_sha256, choice.revision, *TERMINAL_ACTIONS),
        ).fetchone()
        if row is not None:
            raise ReviewChoiceError(
                409,
                "TERMINAL_CONFLICT",
                "another terminal choice already decided this package revision; reopen to continue",
            )

    def _persist_edited_text(
        self,
        choice: ReviewChoice,
        choice_id: str,
        edited_text: bytes | None,
    ) -> str | None:
        """CAS-before-commit: edited bytes are stored before any receipt commit."""
        if choice.action != "EDIT":
            if edited_text is not None:
                raise ReviewChoiceError(
                    422, "EDIT_TEXT_UNEXPECTED", f"edited_text belongs to the EDIT action, not {choice.action}"
                )
            return None
        if not isinstance(edited_text, (bytes, bytearray)) or not edited_text:
            raise ReviewChoiceError(
                422, "EDIT_TEXT_REQUIRED", "the EDIT action requires non-empty edited_text bytes"
            )
        if self.cas is None:
            raise ReviewChoiceError(
                503, "EDIT_TEXT_STORE_UNAVAILABLE", "no content store configured; edited text cannot be persisted"
            )
        try:
            digest = self.cas.put(
                bytes(edited_text),
                media_type="text/plain",
                meta={
                    "modality": "derived",
                    "origin": "human-review-edit",
                    "package_sha256": choice.package_sha256,
                    "revision": choice.revision,
                    "actor": choice.actor,
                    "choice_id": choice_id,
                },
            )
        except Exception as exc:
            raise ReviewChoiceError(
                503, "EDIT_TEXT_STORE_FAILED", f"content store refused the edited text: {type(exc).__name__}"
            ) from exc
        hexpart = digest.split(":", 1)[1] if isinstance(digest, str) else ""
        if not _HEX64.fullmatch(hexpart):
            raise ReviewChoiceError(503, "EDIT_TEXT_STORE_FAILED", "content store returned an unexpected digest")
        return hexpart

    def _forward_to_discipline(self, receipt: ReviewDecisionReceipt) -> str:
        """Hand one durable decision to the configured Discipline gateway.

        Called strictly AFTER the receipt commit. Any gateway failure must not
        erase the receipt: the caller keeps ``PENDING_D_SYNC`` and retries.
        """
        if self.discipline_gateway is None:
            raise ReviewChoiceError(500, "D_SYNC_NOT_CONFIGURED", "no discipline gateway is configured")
        result = self.discipline_gateway(receipt.to_dict())
        if isinstance(result, dict):
            ref = result.get("discipline_ref") or result.get("external_ref")
        elif isinstance(result, str) and result:
            ref = result
        else:
            ref = None
        if not isinstance(ref, str) or not ref:
            ref = f"discipline:{receipt.choice_id}"
        return ref

    def _mark_synced(self, choice_id: str, discipline_ref: str) -> None:
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT receipt_json FROM review_receipts WHERE choice_id=?", (choice_id,)
            ).fetchone()
            if row is None:
                db.rollback()
                return
            data = json.loads(bytes(row[0]).decode("utf-8"))
            data["discipline_ref"] = discipline_ref
            data["d_sync_status"] = D_SYNC_SYNCED
            db.execute(
                "UPDATE review_receipts SET d_sync_status=?, receipt_json=? WHERE choice_id=?",
                (D_SYNC_SYNCED, canonical(data), choice_id),
            )
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def submit(
        self,
        headers: dict[str, str],
        body: bytes,
        *,
        edited_text: bytes | None = None,
    ) -> tuple[int, dict[str, str], dict[str, Any]]:
        """Authenticate, validate, persist and forward one human review choice.

        Returns (status, headers, payload): 202 for a newly accepted decision,
        200 with ``x-review-replayed: true`` for an exact replay. Errors raise
        ReviewChoiceError so in-process callers get typed failures.
        """
        normalized = {str(key).lower(): str(value) for key, value in headers.items()}
        # 1. Authenticate first; the actor is bound from the session only.
        session = self._authenticate(normalized)
        actor = session["actor"]
        # 2. Bounded payload guard before any parsing work.
        if not isinstance(body, (bytes, bytearray)):
            raise ReviewChoiceError(400, "BODY_INVALID", "body must be raw bytes")
        if len(body) > self.max_body_bytes:
            self._record("review.rejected", code="BODY_TOO_LARGE")
            raise ReviewChoiceError(
                413, "BODY_TOO_LARGE", "review choice exceeds the configured payload limit"
            )
        choice, payload_sha256, identity_sha256 = self._parse_choice(bytes(body), actor)
        authorized_package = self.registry.authorize(
            choice.package_sha256, session["user_id"], now=self.clock()
        )
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            package = self.registry.assert_bound(db, choice.package_sha256)
            # 3. Idempotency first: exact replays must succeed even after the
            #    package closed, and must never write derived receipt rows.
            row = db.execute(
                "SELECT payload_sha256,receipt_json FROM review_receipts WHERE identity_sha256=?",
                (identity_sha256,),
            ).fetchone()
            if row is not None:
                if not hmac.compare_digest(row[0], payload_sha256):
                    db.rollback()
                    self._record("review.rejected", code="IDEMPOTENCY_CONFLICT")
                    raise ReviewChoiceError(
                        409,
                        "IDEMPOTENCY_CONFLICT",
                        "the same choice identity was already recorded with different bytes",
                    )
                stored = json.loads(bytes(row[1]).decode("utf-8"))
                db.commit()
                self._record("review.replayed", action=choice.action)
                return 200, {
                    "content-type": "application/json",
                    "x-review-replayed": "true",
                    "cache-control": "no-store",
                }, {"status": "replayed", "receipt": stored}
            # 4. Terminal-conflict guard before any state mutation.
            self._assert_no_terminal(db, choice)
            # 5. Stale-revision guard against the human-visible registry view.
            expected = package["revision"]
            if expected != choice.revision:
                db.rollback()
                self._record("review.rejected", code="STALE_REVISION")
                raise ReviewChoiceError(
                    409,
                    "STALE_REVISION",
                    f"choice revision {choice.revision} is stale; the package is at revision {expected}",
                )
            # 6. Package lifecycle routing.
            if package["status"] == "closed":
                if choice.action != "REOPEN":
                    db.rollback()
                    self._record("review.rejected", code="PACKAGE_CLOSED")
                    raise ReviewChoiceError(
                        409,
                        "PACKAGE_CLOSED",
                        "package revision is decided; submit REOPEN to continue work",
                    )
            elif choice.action == "REOPEN":
                db.rollback()
                self._record("review.rejected", code="REOPEN_NOT_ALLOWED")
                raise ReviewChoiceError(409, "REOPEN_NOT_ALLOWED", "only a closed package can be reopened")
            if choice.action == "DEFER" and self.discipline_gateway is None:
                db.rollback()
                self._record("review.rejected", code="DEFER_NOT_CONFIGURED")
                raise ReviewChoiceError(
                    422,
                    "DEFER_NOT_CONFIGURED",
                    "DEFER requires a configured discipline gateway; refusing to record an unforwarded deferral",
                )
            choice_id = uuid.uuid4().hex
            edited_sha = self._persist_edited_text(choice, choice_id, edited_text)
            d_sync_status = D_SYNC_NOT_CONFIGURED if self.discipline_gateway is None else D_SYNC_PENDING
            receipt = ReviewDecisionReceipt(
                choice_id=choice_id,
                package_sha256=choice.package_sha256,
                revision=choice.revision,
                action=choice.action,
                actor=actor,
                note=choice.note,
                edited_text_sha256=edited_sha,
                discipline_ref=None,
                d_sync_status=d_sync_status,
                payload_sha256=payload_sha256,
                identity_sha256=identity_sha256,
                received_at=self.clock(),
                authorization_policy=authorized_package["authorization"]["schema"],
                authorization_subject=session["user_id"],
            )
            # 7. Write-ahead commit: the receipt is durable before any return
            #    and before any downstream effect is attempted.
            db.execute(
                "INSERT INTO review_receipts"
                "(identity_sha256,payload_sha256,choice_id,package_sha256,revision,action,"
                "d_sync_status,receipt_json,received_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    identity_sha256,
                    payload_sha256,
                    choice_id,
                    choice.package_sha256,
                    choice.revision,
                    choice.action,
                    d_sync_status,
                    canonical(receipt.to_dict()),
                    receipt.received_at,
                ),
            )
            if choice.action == "REOPEN":
                self.registry.apply_reopen(db, choice.package_sha256, clock=self.clock)
            elif choice.is_terminal():
                self.registry.apply_terminal(db, choice.package_sha256, choice_id, clock=self.clock)
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
        self._record("review.accepted", action=choice.action)
        if self.discipline_gateway is not None:
            try:
                discipline_ref = self._forward_to_discipline(receipt)
            except Exception:  # noqa: BLE001 — a gateway failure must never lose the committed decision
                # The decision stays committed as PENDING_D_SYNC; retry later.
                self._record("review.d_sync_failed", action=choice.action)
            else:
                self._mark_synced(choice_id, discipline_ref)
                receipt = ReviewDecisionReceipt(
                    **{**receipt.to_dict(), "discipline_ref": discipline_ref, "d_sync_status": D_SYNC_SYNCED}
                )
        return 202, {
            "content-type": "application/json",
            "x-review-replayed": "false",
            "cache-control": "no-store",
        }, {
            "status": "accepted",
            "actor": actor,
            "d_sync_status": receipt.d_sync_status,
            "receipt": receipt.to_dict(),
        }

    def submit_human_choice(
        self, headers: dict[str, str], envelope: dict
    ) -> tuple[int, dict[str, str], dict[str, Any]]:
        """Durably accept a canonical TZ §6.2 HumanChoice without lossy legacy mapping.

        The exact caller-supplied choice_id is the primary key and is forwarded
        unchanged to the Discipline gateway. The authenticated session supplies
        actor_ref; client actor fields are never trusted. Nemoy remains explicitly
        NOT_CONFIGURED until a real witness adapter is injected.
        """
        from .human_choice_contract import validate_human_choice, HumanChoiceContractError

        normalized = {str(k).lower(): str(v) for k, v in headers.items()}
        session = self._authenticate(normalized)
        actor_ref = f"person:{session['user_id']}"
        if not isinstance(envelope, dict):
            raise ReviewChoiceError(422, "INVALID_ENVELOPE", "HumanChoice must be a JSON object")
        try:
            # Resolve the immutable package by the canonical content hash and
            # validate all review/source/candidate lineage before persistence.
            review_id = envelope.get("review_id")
            package_matches = []
            db = self._connect()
            try:
                rows = db.execute(
                    "SELECT package_sha256 FROM review_package_payloads ORDER BY package_sha256"
                ).fetchall()
                for row in rows:
                    candidate = self.registry.get_package(row["package_sha256"])
                    if candidate and candidate.get("review_id") == review_id:
                        package_matches.append((row["package_sha256"], candidate))
            finally:
                db.close()
            if len(package_matches) != 1:
                raise ReviewChoiceError(404, "REVIEW_NOT_FOUND", "review is unavailable")
            package_sha, package = package_matches[0]
            package = self.registry.authorize(package_sha, session["user_id"], now=self.clock())
            event = validate_human_choice(
                envelope, package, authenticated_actor_ref=actor_ref
            )
        except HumanChoiceContractError as exc:
            raise ReviewChoiceError(422, "HUMAN_CHOICE_INVALID", str(exc)) from None

        body = canonical(event)
        payload_sha = hashlib.sha256(body).hexdigest()
        now = self.clock()
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                "SELECT payload_sha256,event_json,discipline_status,discipline_ref,"
                "nemoy_status,nemoy_ref FROM human_choice_receipts WHERE choice_id=?",
                (event["choice_id"],),
            ).fetchone()
            if existing is None:
                idem = db.execute(
                    "SELECT choice_id FROM human_choice_receipts WHERE idempotency_key=?",
                    (event["idempotency_key"],),
                ).fetchone()
                if idem is not None:
                    raise ReviewChoiceError(409, "IDEMPOTENCY_CONFLICT",
                                            "idempotency_key already belongs to another choice_id")
                discipline_status = D_SYNC_PENDING if self.discipline_gateway else D_SYNC_NOT_CONFIGURED
                receipt = {
                    "choice_id": event["choice_id"],
                    "event": event,
                    "package_sha256": package_sha,
                    "payload_sha256": payload_sha,
                    "actor_ref": actor_ref,
                    "authorization_policy": package["authorization"]["schema"],
                    "authorization_subject": session["user_id"],
                    "discipline_status": discipline_status,
                    "discipline_ref": None,
                    "nemoy_status": "PENDING" if self.discipline_gateway else "NOT_CONFIGURED",
                    "nemoy_ref": None,
                    "received_at": now,
                }
                db.execute(
                    "INSERT INTO human_choice_receipts"
                    "(choice_id,idempotency_key,payload_sha256,review_id,review_revision,run_id,"
                    "actor_ref,event_json,discipline_status,discipline_ref,nemoy_status,nemoy_ref,received_at)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (event["choice_id"], event["idempotency_key"], payload_sha,
                     event["review_id"], event["review_revision"], event["run_id"],
                     actor_ref, canonical(receipt), discipline_status, None,
                     "PENDING" if self.discipline_gateway else "NOT_CONFIGURED", None, now),
                )
                db.commit()
                status = 202
                replayed = False
            else:
                if not hmac.compare_digest(existing["payload_sha256"], payload_sha):
                    raise ReviewChoiceError(409, "CHOICE_ID_CONFLICT",
                                            "choice_id already exists with different canonical event bytes")
                receipt = json.loads(bytes(existing["event_json"]).decode("utf-8"))
                db.commit()
                status = 200
                replayed = True
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

        # Delivery is deliberately after the durable write. A crash or peer
        # outage leaves the same choice_id in a retryable receipt.
        if self.discipline_gateway and receipt["discipline_status"] != D_SYNC_SYNCED:
            try:
                result = self.discipline_gateway(dict(receipt))
                ref = (result.get("discipline_ref") or result.get("external_ref")
                       if isinstance(result, dict) else result)
                if not isinstance(ref, str) or not ref:
                    raise RuntimeError("Discipline gateway returned no durable reference")
                witness = result.get("nemoy_witness") if isinstance(result, dict) else None
                if not isinstance(witness, dict):
                    raise RuntimeError("Nemoy witness receipt missing; cross-system sync remains pending")
            except Exception:
                pass
            else:
                db = self._connect()
                try:
                    db.execute("BEGIN IMMEDIATE")
                    stored = db.execute(
                        "SELECT event_json FROM human_choice_receipts WHERE choice_id=?",
                        (event["choice_id"],),
                    ).fetchone()
                    latest = json.loads(bytes(stored["event_json"]).decode("utf-8"))
                    latest["discipline_status"] = D_SYNC_SYNCED
                    latest["discipline_ref"] = ref
                    latest["nemoy_status"] = "WITNESSED"
                    latest["nemoy_ref"] = witness.get("witness_id") or witness.get("finding_id") or event["choice_id"]
                    db.execute(
                        "UPDATE human_choice_receipts SET discipline_status=?,discipline_ref=?,"
                        "nemoy_status=?,nemoy_ref=?,event_json=? WHERE choice_id=?",
                        (D_SYNC_SYNCED, ref, "WITNESSED", latest["nemoy_ref"],
                         canonical(latest), event["choice_id"]),
                    )
                    db.commit()
                    receipt = latest
                except Exception:
                    db.rollback()
                    raise
                finally:
                    db.close()

        return status, {
            "content-type": "application/json",
            "cache-control": "no-store",
            "x-review-replayed": "true" if replayed else "false",
        }, {"status": "replayed" if replayed else "accepted", "receipt": receipt}

    def retry_pending_human_choices(self) -> dict[str, int]:
        """Retry canonical Discipline→Nemoy delivery using the original choice_id."""
        if self.discipline_gateway is None:
            return {"attempted": 0, "synced": 0, "still_pending": 0}
        db = self._connect()
        try:
            rows = db.execute(
                "SELECT choice_id,event_json FROM human_choice_receipts "
                "WHERE discipline_status=? OR nemoy_status='PENDING' ORDER BY received_at",
                (D_SYNC_PENDING,),
            ).fetchall()
        finally:
            db.close()
        synced = 0
        for row in rows:
            receipt = json.loads(bytes(row["event_json"]).decode("utf-8"))
            try:
                result = self.discipline_gateway(receipt)
                ref = result.get("discipline_ref") if isinstance(result, dict) else None
                witness = result.get("nemoy_witness") if isinstance(result, dict) else None
                if not isinstance(ref, str) or not ref or not isinstance(witness, dict):
                    raise RuntimeError("peer gateway did not confirm both Discipline and Nemoy")
            except Exception:
                continue
            receipt["discipline_status"] = D_SYNC_SYNCED
            receipt["discipline_ref"] = ref
            receipt["nemoy_status"] = "WITNESSED"
            receipt["nemoy_ref"] = witness.get("witness_id") or witness.get("finding_id") or row["choice_id"]
            db = self._connect()
            try:
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "UPDATE human_choice_receipts SET discipline_status=?,discipline_ref=?,"
                    "nemoy_status=?,nemoy_ref=?,event_json=? WHERE choice_id=?",
                    (D_SYNC_SYNCED, ref, "WITNESSED", receipt["nemoy_ref"],
                     canonical(receipt), row["choice_id"]),
                )
                db.commit()
                synced += 1
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()
        return {"attempted": len(rows), "synced": synced, "still_pending": len(rows) - synced}

    def replay_human_choice(self, headers: dict[str, str], choice_id: str) -> dict:
        """Authenticated readback of one canonical choice after process restart."""
        self._authenticate({str(k).lower(): str(v) for k, v in headers.items()})
        if not isinstance(choice_id, str) or not choice_id:
            raise ReviewChoiceError(422, "CHOICE_ID_INVALID", "choice_id is required")
        db = self._connect()
        try:
            row = db.execute(
                "SELECT event_json,review_id FROM human_choice_receipts WHERE choice_id=?", (choice_id,)
            ).fetchone()
        finally:
            db.close()
        if row is None:
            raise ReviewChoiceError(404, "REVIEW_NOT_FOUND", "review is unavailable")
        package_sha, _ = self.registry.find_package_by_review_id(row["review_id"])
        session = self._authenticate({str(k).lower(): str(v) for k, v in headers.items()})
        self.registry.authorize(package_sha, session["user_id"], now=self.clock())
        return json.loads(bytes(row["event_json"]).decode("utf-8"))

    def replay(self, headers: dict[str, str], body: bytes) -> tuple[int, dict[str, str], dict[str, Any]]:
        """Read-only recovery view of the stored decision for one exact payload.

        Used after a crash or reconnect: an exact replay returns the committed
        receipt, a changed payload conflicts, an unknown identity is 404.
        Performs no writes.
        """
        normalized = {str(key).lower(): str(value) for key, value in headers.items()}
        session = self._authenticate(normalized)
        actor = session["actor"]
        if not isinstance(body, (bytes, bytearray)):
            raise ReviewChoiceError(400, "BODY_INVALID", "body must be raw bytes")
        if len(body) > self.max_body_bytes:
            raise ReviewChoiceError(413, "BODY_TOO_LARGE", "review choice exceeds the configured payload limit")
        choice, payload_sha256, identity_sha256 = self._parse_choice(bytes(body), actor)
        self.registry.authorize(choice.package_sha256, session["user_id"], now=self.clock())
        db = self._connect()
        try:
            row = db.execute(
                "SELECT payload_sha256,receipt_json FROM review_receipts WHERE identity_sha256=?",
                (identity_sha256,),
            ).fetchone()
        finally:
            db.close()
        if row is None:
            raise ReviewChoiceError(404, "CHOICE_NOT_RECORDED", "no stored decision for this choice identity")
        if not hmac.compare_digest(row[0], payload_sha256):
            raise ReviewChoiceError(
                409, "IDEMPOTENCY_CONFLICT", "stored choice identity was recorded with different bytes"
            )
        stored = json.loads(bytes(row[1]).decode("utf-8"))
        self._record("review.replayed", action=choice.action)
        return 200, {
            "content-type": "application/json",
            "x-review-replayed": "true",
            "cache-control": "no-store",
        }, {"status": "replayed", "receipt": stored}

    def stored_choice(self, package_sha256: str) -> dict | None:
        """Latest committed decision for one package, or None when undecided."""
        sha = self.registry.validate_sha256(package_sha256)
        db = self._connect()
        try:
            row = db.execute(
                "SELECT receipt_json FROM review_receipts WHERE package_sha256=?"
                " ORDER BY revision DESC, received_at DESC, rowid DESC LIMIT 1",
                (sha,),
            ).fetchone()
        finally:
            db.close()
        if row is None:
            return None
        return json.loads(bytes(row[0]).decode("utf-8"))

    def pending_d_sync(self) -> list[dict]:
        """Durable decisions not yet acknowledged by the discipline gateway."""
        db = self._connect()
        try:
            rows = db.execute(
                "SELECT receipt_json FROM review_receipts WHERE d_sync_status=?"
                " ORDER BY received_at, rowid",
                (D_SYNC_PENDING,),
            ).fetchall()
        finally:
            db.close()
        return [json.loads(bytes(row[0]).decode("utf-8")) for row in rows]

    def retry_pending_d_sync(self) -> dict[str, int]:
        """Retry every PENDING_D_SYNC receipt against the discipline gateway.

        Receipts stay committed and untouched on failure; only a confirmed
        hand-off flips the marker to SYNCED. Without a configured gateway the
        retries are honestly reported as still pending.
        """
        rows = self.pending_d_sync()
        synced = 0
        for data in rows:
            receipt = ReviewDecisionReceipt.from_stored(data)
            try:
                discipline_ref = self._forward_to_discipline(receipt)
            except Exception:  # noqa: BLE001 — failed retries stay PENDING_D_SYNC, never erased
                self._record("review.d_sync_retry_failed", choice_id=receipt.choice_id)
                continue
            self._mark_synced(receipt.choice_id, discipline_ref)
            synced += 1
        self._record("review.d_sync_retry", attempted=len(rows), synced=synced)
        return {"attempted": len(rows), "synced": synced, "still_pending": len(rows) - synced}

    def to_cloudevent(self, receipt: ReviewDecisionReceipt | dict) -> dict:
        """Wrap one decision receipt as a CloudEvents 1.0 structured event."""
        data = receipt.to_dict() if isinstance(receipt, ReviewDecisionReceipt) else dict(receipt)
        if not isinstance(data.get("choice_id"), str) or not data["choice_id"]:
            raise ReviewChoiceError(422, "RECEIPT_INVALID", "receipt must carry a choice_id")
        event = make_cloudevent(
            REVIEW_DECISION_EVENT_TYPE,
            REVIEW_DECISION_SOURCE,
            {"schema": CHOICE_SCHEMA, "receipt": data},
            subject=data["choice_id"],
        )
        problems = validate_cloudevent(event)
        if problems:
            raise ReviewChoiceError(
                500, "CLOUDEVENT_INVALID", "generated CloudEvent failed validation: " + ", ".join(problems)
            )
        return event
