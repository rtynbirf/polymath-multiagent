# USE-056 live WSGI deployment runbook

This is an operator runbook for the existing `use.review_service:app` composition root. It does not claim that a host has been provisioned.

## Required checkout layout

Keep the three source checkouts separate and pinned to reviewed commits:

- USE: this repository, `projects/USE/prototype`
- Discipline: the real `rtynbirf/disciplina-myshleniya` checkout (must contain `thinking_engine/model.py` and `thinking_engine/store.py`)
- Nemoy: the real `rtynbirf/nemoy-svidetel` checkout (must contain `nemoy_witness.py` and `branch_reconciliation.py`)

Do not substitute the test doubles or the USE witness mirror for these peer checkouts.

## Persistent storage contract

Use a local filesystem volume with restrictive ownership and backup/restore. Do not put SQLite or the append-only Nemoy ledger on an object-store mount or ephemeral container layer.

| Variable | Example path | Purpose |
|---|---|---|
| `USE_DISCIPLINE_DB` | `/var/lib/use056/discipline/events.sqlite3` | Existing Discipline EventStore |
| `USE_NEMOY_LEDGER` | `/var/lib/use056/nemoy/WITNESS_LEDGER.jsonl` | Existing Nemoy witness chain |
| `USE_REVIEW_DB` | `/var/lib/use056/review/review.sqlite3` | Review package registry + durable HumanChoice receipts |

All three parent directories must be writable by the service account. Back up the SQLite databases consistently (SQLite backup API or stop the service); copy the Nemoy ledger without modifying its bytes. Test restore and chain verification before accepting traffic.

## Environment

Set these variables in the service manager's secret/environment facility:

- `USE_DISCIPLINE_PATH`: absolute path to the Discipline checkout
- `USE_NEMOY_PATH`: absolute path to the Nemoy checkout
- `USE_DISCIPLINE_DB`, `USE_NEMOY_LEDGER`, `USE_REVIEW_DB`: persistent paths above
- `SINGULYAR_BASE_URL`: public HTTPS origin of the live Singulyar server (no path)

The Singulyar server separately needs `USE_REVIEW_DECISIONS_URL=https://<USE-host>/v1/review-decisions`. Keep that value server-side; never expose it to browser JavaScript.

## Install and start

From the USE prototype directory in a Python 3.10+ virtual environment:

```sh
python -m pip install --upgrade pip
python -m pip install gunicorn
# Install this prototype's declared dependencies using the repository's normal
# project setup; do not install unpinned peer packages from arbitrary sources.
gunicorn --workers 1 --threads 4 --bind 127.0.0.1:8080 use.review_service:app
```

Terminate TLS at a reverse proxy and proxy only to loopback. Restrict ingress to the Singulyar server and trusted operators. Do not expose port 8080 publicly. Run one worker: SQLite and the peer stores are durable, but this composition root currently owns one long-lived Discipline EventStore instance and has no multi-worker coordination contract.

## Acceptance gates

1. Confirm `GET /healthz` returns 200 and `discipline_event_store.ok=true`.
2. Verify the review SQLite DB, Discipline DB and Nemoy ledger are on the intended persistent volume and survive service restart.
3. Register a real ReviewPackage through the authenticated package-registration path. Its exact SHA-256 must match the canonical package bytes.
4. Sign in through the existing Door 19 session and submit a decision against that registered package. A manually typed hash is not evidence that the reviewer saw the package.
5. Read back the returned `choice_id` from USE and verify the same ID in the Discipline EventStore and Nemoy witness. Verify hashes/chain, not just HTTP 200.
6. Restart USE, Discipline and Nemoy processes; replay/read back the same decision and re-verify all stores.
7. Only then change the sync state from `UNSYNCED` under the project's explicit reconciliation procedure.

## Current limitation

No production host, DNS name, TLS certificate, service supervisor, peer checkout locations or persistent-volume mount have been supplied/verified in this execution environment. Therefore deployment and live human acceptance remain OPEN. Never use example hostnames or the test suite as production evidence.
