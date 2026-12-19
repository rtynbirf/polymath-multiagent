#!/usr/bin/env python3
"""Read-only or explicitly opt-in live acceptance probe for Singulyar -> USE.

Required environment:
  SINGULYAR_BASE_URL             HTTPS Singulyar origin
  SINGULYAR_REVIEWER_TOKEN       token for the assigned reviewer
  SINGULYAR_EXPECTED_USER_ID     expected immutable Singulyar user id
  USE_REVIEW_BASE_URL            HTTPS USE review service origin
  USE_REVIEW_PACKAGE_SHA256      immutable package SHA-256

Optional:
  SINGULYAR_UNASSIGNED_TOKEN     second, valid user not in package audience

Write-mode (staging only; creates a durable HumanChoice + peer side effects):
  USE_REVIEW_ALLOW_WRITE=YES
  --submit-envelope PATH         exact canonical HumanChoice JSON; action must be DEFER

The script never prints bearer tokens or response bodies on failure.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

class _NoRedirectHandler(HTTPRedirectHandler):
    """Do not forward bearer credentials to a redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_OPENER = build_opener(_NoRedirectHandler())


class ProbeError(RuntimeError):
    pass


def _origin(value: str, name: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ProbeError(f"{name} must be an absolute HTTPS URL")
    if parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
        raise ProbeError(f"{name} must not contain credentials, query, or fragment")
    return value.rstrip("/")


def _request(url: str, token: str, *, method: str = "GET", payload: dict | None = None):
    body = None if payload is None else json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = Request(url, data=body, headers=headers, method=method)
    try:
        with _OPENER.open(req, timeout=8) as response:
            raw = response.read(262145)
            if len(raw) > 262144:
                raise ProbeError("upstream response exceeds 256 KiB")
            try:
                data = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise ProbeError("upstream returned invalid JSON") from None
            return response.status, data
    except HTTPError as exc:
        # Do not include body, URL query, or credentials in diagnostic output.
        return exc.code, None
    except (URLError, TimeoutError, OSError):
        raise ProbeError("upstream connection failed") from None


def _require_status(status: int, expected: int, label: str) -> None:
    if status != expected:
        raise ProbeError(f"{label}: expected HTTP {expected}, received HTTP {status}")


def _require_staging_write_gate(env: dict[str, str]) -> None:
    if env.get("USE_REVIEW_ALLOW_WRITE") != "YES":
        raise ProbeError("write mode requires USE_REVIEW_ALLOW_WRITE=YES")
    if env.get("SINGULYAR_ENVIRONMENT") != "staging" or env.get("USE_REVIEW_ENVIRONMENT") != "staging":
        raise ProbeError("write mode is restricted to explicitly marked staging environments")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submit-envelope", type=Path, help="opt-in staging write: submit one DEFER HumanChoice")
    parser.add_argument("--choice-id", help="read back an existing receipt (e.g. after a service restart)")
    args = parser.parse_args()
    if args.submit_envelope and args.choice_id:
        parser.error("--submit-envelope and --choice-id are mutually exclusive")

    try:
        singulyar = _origin(os.environ["SINGULYAR_BASE_URL"], "SINGULYAR_BASE_URL")
        use = _origin(os.environ["USE_REVIEW_BASE_URL"], "USE_REVIEW_BASE_URL")
        reviewer_token = os.environ["SINGULYAR_REVIEWER_TOKEN"]
        expected_user = os.environ["SINGULYAR_EXPECTED_USER_ID"]
        package_sha = os.environ["USE_REVIEW_PACKAGE_SHA256"]
        if not reviewer_token or not expected_user or not _SHA256.fullmatch(package_sha):
            raise ProbeError("reviewer token, expected user id, and lowercase package SHA-256 are required")

        status, identity = _request(singulyar + "/api/me", reviewer_token)
        _require_status(status, 200, "Singulyar /api/me")
        user = identity.get("user") if isinstance(identity, dict) else None
        actual_user = user.get("id") if isinstance(user, dict) else None
        if actual_user != expected_user:
            raise ProbeError("Singulyar identity does not match SINGULYAR_EXPECTED_USER_ID")
        print("PASS: live Singulyar bearer session resolves to the expected reviewer subject")

        status, package_result = _request(use + "/v1/review-packages/" + package_sha, reviewer_token)
        _require_status(status, 200, "assigned reviewer package read")
        package = package_result.get("package") if isinstance(package_result, dict) else None
        audience = package.get("authorization") if isinstance(package, dict) else None
        if not isinstance(audience, dict) or audience.get("schema") != "singulyar.review.authorization/1":
            raise ProbeError("review package is missing the versioned reviewer audience")
        subjects = audience.get("reviewer_subjects")
        if not isinstance(subjects, list) or expected_user not in subjects:
            raise ProbeError("expected reviewer is not in the package audience")
        print("PASS: assigned reviewer can read the immutable ReviewPackage")

        outsider_token = os.environ.get("SINGULYAR_UNASSIGNED_TOKEN")
        if outsider_token:
            status, outsider_identity = _request(singulyar + "/api/me", outsider_token)
            _require_status(status, 200, "unassigned Singulyar /api/me")
            outsider_profile = outsider_identity.get("user") if isinstance(outsider_identity, dict) else None
            outsider_user = outsider_profile.get("id") if isinstance(outsider_profile, dict) else None
            if not outsider_user or outsider_user == expected_user:
                raise ProbeError("unassigned token must resolve to a different valid Singulyar subject")
            status, _ = _request(use + "/v1/review-packages/" + package_sha, outsider_token)
            _require_status(status, 404, "unassigned reviewer package read")
            print("PASS: unrelated authenticated user receives non-enumerating 404")

        if args.submit_envelope:
            _require_staging_write_gate(os.environ)
            envelope = json.loads(args.submit_envelope.read_text(encoding="utf-8"))
            if "DEFER" not in package.get("allowed_actions", []):
                raise ProbeError("staging package does not permit the DEFER action")
            if not isinstance(envelope, dict) or envelope.get("action") != "DEFER":
                raise ProbeError("live acceptance write is restricted to a DEFER HumanChoice")
            if envelope.get("actor_ref") != "person:" + expected_user:
                raise ProbeError("HumanChoice actor_ref must match the authenticated reviewer")
            if envelope.get("review_id") != package.get("review_id"):
                raise ProbeError("HumanChoice review_id does not match the fetched package")
            if envelope.get("review_revision") != package.get("review_revision"):
                raise ProbeError("HumanChoice revision does not match the fetched package")
            status, submitted = _request(use + "/v1/human-choices", reviewer_token, method="POST", payload=envelope)
            if status not in (200, 202):
                raise ProbeError(f"HumanChoice submission failed with HTTP {status}")
            receipt = submitted.get("receipt") if isinstance(submitted, dict) else None
            choice_id = receipt.get("choice_id") if isinstance(receipt, dict) else None
            if not isinstance(choice_id, str) or not choice_id:
                raise ProbeError("HumanChoice submission returned no durable receipt id")
            status, readback = _request(use + "/v1/human-choices/" + choice_id, reviewer_token)
            _require_status(status, 200, "assigned reviewer receipt readback")
            stored_receipt = readback.get("receipt") if isinstance(readback, dict) else None
            if not isinstance(stored_receipt, dict) or stored_receipt.get("choice_id") != choice_id:
                raise ProbeError("receipt readback did not match submitted choice_id")
            if (
                stored_receipt.get("discipline_status") != "SYNCED"
                or not stored_receipt.get("discipline_ref")
                or stored_receipt.get("nemoy_status") != "WITNESSED"
                or not stored_receipt.get("nemoy_ref")
            ):
                raise ProbeError("HumanChoice is durable but Discipline/Nemoy are not both confirmed")
            print("PASS: HumanChoice submit, Discipline sync, Nemoy witness, and receipt readback")

            if outsider_token:
                status, _ = _request(use + "/v1/human-choices/" + choice_id, outsider_token)
                _require_status(status, 404, "unassigned reviewer receipt readback")
                print("PASS: unrelated authenticated user cannot replay the receipt")
        elif args.choice_id:
            status, readback = _request(use + "/v1/human-choices/" + args.choice_id, reviewer_token)
            _require_status(status, 200, "post-restart receipt readback")
            stored_receipt = readback.get("receipt") if isinstance(readback, dict) else None
            if not isinstance(stored_receipt, dict) or stored_receipt.get("choice_id") != args.choice_id:
                raise ProbeError("post-restart receipt readback did not match choice_id")
            if (
                stored_receipt.get("discipline_status") != "SYNCED"
                or not stored_receipt.get("discipline_ref")
                or stored_receipt.get("nemoy_status") != "WITNESSED"
                or not stored_receipt.get("nemoy_ref")
            ):
                raise ProbeError("post-restart receipt lost Discipline/Nemoy confirmation")
            print("PASS: receipt and both peer references survived service restart")
            if outsider_token:
                status, _ = _request(use + "/v1/human-choices/" + args.choice_id, outsider_token)
                _require_status(status, 404, "post-restart unassigned reviewer receipt readback")
                print("PASS: unrelated authenticated user remains unable to replay the receipt")
        else:
            print("INFO: read-only mode; no HumanChoice or peer side effects were created")

        return 0
    except KeyError as exc:
        print(f"FAIL: missing required environment variable {exc.args[0]}", file=sys.stderr)
        return 2
    except (ProbeError, OSError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
