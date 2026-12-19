# USE-056 live Singulyar acceptance

This procedure verifies the real Singulyar bearer session against the pinned server contract
(`GET /api/me` returns `{user:{id,...}}`) and the deployed USE review API. The automated
CI suite does not replace this live check.

## Preconditions

- Deploy the USE review service from the reviewed PR head with HTTPS termination.
- Use a staging Singulyar account and a staging ReviewPackage, not a production decision.
- The package must have `authorization.schema = singulyar.review.authorization/1`,
  list the assigned Singulyar user ID, and allow `DEFER`.
- For cross-user checks, obtain a second valid Singulyar token whose subject is not in the
  package audience.
- Store bearer tokens in a secret manager or protected process environment. Never paste
  them into command arguments, CI logs, tickets, or source files.

## Read-only identity + audience probe

Run from `projects/USE/prototype`:

```sh
export SINGULYAR_BASE_URL='https://<staging-singulyar-origin>'
export SINGULYAR_REVIEWER_TOKEN='<from-secret-manager>'
export SINGULYAR_EXPECTED_USER_ID='<immutable-singulyar-user-id>'
export USE_REVIEW_BASE_URL='https://<staging-use-origin>'
export USE_REVIEW_PACKAGE_SHA256='<64-lowercase-hex-package-sha256>'
export SINGULYAR_UNASSIGNED_TOKEN='<optional-second-valid-user-token>'
python scripts/singulyar_live_acceptance.py
```

Expected results:
- Singulyar `/api/me` resolves the exact expected user ID.
- Assigned reviewer reads the immutable ReviewPackage (HTTP 200).
- If the second token is provided, the unrelated user receives non-enumerating HTTP 404.

This mode is read-only and does not create HumanChoice, Discipline, or Nemoy records.

## Explicit staging HumanChoice roundtrip

Only use a disposable staging package and staging Discipline/Nemoy peers. This step creates
a durable HumanChoice and downstream peer events; it is not a harmless health check.

Prepare `/secure/path/defer-choice.json` as a complete canonical
`singulyar.review.choice/1` envelope using the exact package lineage and a fresh,
unique `choice_id` and `idempotency_key`. Set `action` to `DEFER`,
`actor_ref` to `person:<expected-user-id>`, and include the source and candidate IDs/hashes
from the immutable package. Do not invent lineage values.

Then explicitly enable the write gate:

```sh
export USE_REVIEW_ALLOW_WRITE=YES
export SINGULYAR_ENVIRONMENT=staging
export USE_REVIEW_ENVIRONMENT=staging
python scripts/singulyar_live_acceptance.py --submit-envelope /secure/path/defer-choice.json
```

Expected results:
- HumanChoice submission returns HTTP 202 (new) or 200 (exact replay).
- The assigned reviewer can read the durable receipt back.
- If the unrelated user's token is configured, that user receives HTTP 404 for the same receipt.
- The probe requires `discipline_status=SYNCED`, a non-empty Discipline reference,
  `nemoy_status=WITNESSED`, and a non-empty Nemoy reference. Pending/unconfigured status fails.
- Restart the staging USE service, then verify durable receipt recovery:

```sh
python scripts/singulyar_live_acceptance.py --choice-id '<returned-choice-id>'
```

- The post-restart mode verifies both peer references survived and repeats the unrelated-user 404 check.

The probe never prints tokens or response bodies on errors and refuses redirects. Do not run
write mode against production or a package that represents a real user decision.

## Release evidence to attach

Record only: UTC timestamp, deployed commit SHAs, staging host identifiers (no credentials),
expected reviewer subject ID, package SHA, HTTP status outcomes, choice ID, Discipline reference,
Nemoy witness reference, and whether the receipt survived a service restart. Redact personal
data and all bearer/session credentials. A passing run must be reviewed by a human before
closing the production release gate.
