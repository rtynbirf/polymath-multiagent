# USE-056 authenticated HumanChoice service

This deployment runs the WSGI review-decision route as a separate USE service.
It reuses the checked-out Discipline of Thinking and Nemoy repositories; it
does not copy or reimplement their engines.

## Runtime contract

- WSGI: `use.review_service:app`
- Health/readiness: `GET /healthz` (includes a live Discipline EventStore integrity check)
- Immutable review package: `GET /v1/review-packages/<package_sha256>` (authenticated, audience-checked)
- Canonical HumanChoice submission: `POST /v1/human-choices`
- Durable HumanChoice receipt readback: `GET /v1/human-choices/<choice_id>` (authenticated, audience-checked)
- Legacy compatibility routes remain available at `POST /v1/review-decisions` and `GET /v1/review-decisions/<package_sha256>`; new acceptance uses the canonical HumanChoice routes above.
- Singulyar authentication: every request's `Authorization: Bearer <token>`
  is validated against the live Singulyar `GET /api/me` endpoint. The actor is
  derived from the returned `user.id`; it is never accepted from request JSON.
- Durable state: Discipline SQLite EventStore, Nemoy's upstream JSONL witness
  ledger, and USE review SQLite database are stored under the named Docker
  volume `use-human-review-data`.

The Singulyar server currently implements `GET /api/me` behind its bearer
authentication middleware (`server/server.mjs`, route around lines 275–290).
Its bearer tokens are process-memory state with a 12-hour TTL, so a Singulyar
server restart invalidates existing tokens; the browser must re-authenticate.

## Configure and start

1. Place the existing peer checkouts on the deployment host. Do not edit them
   through this service:
   - `disciplina-myshleniya`
   - `nemoy-svidetel`
2. Copy `.env.example` to `.env` and set absolute peer checkout paths plus
   the real HTTPS Singulyar origin.
3. Start: `docker compose --env-file .env -f compose.yml up -d --build`.
4. Verify: `docker compose --env-file .env -f compose.yml ps` and
   `curl -fsS http://127.0.0.1:8080/healthz`.
5. Put the service behind the deployment's TLS reverse proxy. Keep the
   container listener bound to loopback; do not publish port 8080 publicly.
   Proxy only the review routes and preserve the Authorization header.
6. In the Singulyar host configuration, proxy the review routes on the same
   HTTPS origin as the PWA, or configure an exact-origin CORS policy in a
   separately reviewed change. Do not use wildcard CORS.

## Real-human acceptance procedure

1. Sign in to the real Singulyar PWA. Its login flow obtains the bearer token
   using the existing challenge/signature endpoints; the token is not a
   password and must not be written to logs, CI output, issue comments or
   evidence artifacts.
2. Build/register the actual immutable ReviewPackage in USE and deliver its
   request to the signed-in Singulyar review surface. The registered
   `package_sha256` and `revision` must match the package shown to the person.
3. The person chooses an action in the real UI. The UI sends the exact
   canonical HumanChoice envelope to `POST /v1/human-choices` with the current
   Singulyar bearer token. The live acceptance probe currently restricts its
   write-mode smoke test to `DEFER`; that is an operationally safe probe, not
   evidence that a real human-choice UI is already integrated.
4. Verify the response actor equals the `user.id` returned by Singulyar
   `/api/me`; read the immutable package through
   `GET /v1/review-packages/<package_sha256>` using the same live session.
5. Verify the exact `choice_id` appears once in Discipline's
   `USE_HUMAN_REVIEW_DECISION` event stream and once in Nemoy's verified
   witness ledger. Restart all three services, then repeat
   `GET /v1/human-choices/<choice_id>` with the assigned session and verify
   no duplicate event/witness is appended.

## Operational boundaries

- Gunicorn uses one worker and four threads: the Discipline EventStore object
  is process-local, while SQLite provides durable transaction serialization.
  Do not scale horizontally until a shared-store ownership/locking strategy is
  designed and tested.
- The image contains the USE prototype only. Discipline and Nemoy are mounted
  read-only from host peer checkouts; their durable data is written only under
  `/var/lib/use` where Nemoy's existing module-level ledger path is redirected.
- TLS termination, domain/DNS, firewall, backups, volume retention and secret
  management belong to the host deployment.
- This deployment does not create/register ReviewPackages or add a Singulyar
  frontend review screen. Those are separate delivery/UI integration steps;
  an API-only POST is not a human roundtrip.
- No real human decision is claimed until the procedure above is completed.
