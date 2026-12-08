"""Durable HumanChoice -> Discipline -> Nemoy hand-off.

The Discipline event is appended to the existing ThinkingModel EventStore.
The Nemoy witness is emitted only after that append and carries the exact
choice_id plus the Discipline event identity. Both writes are idempotent.
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Callable


class HumanChoiceGatewayError(RuntimeError):
    pass


def _canonical_hash(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class HumanChoiceDisciplineNemoyGateway:
    def __init__(
        self,
        thinking_model: Any,
        *,
        nemoy_append: Callable[[dict, str], dict] | None = None,
        clock: Callable[[], float] = time.time,
    ):
        if not callable(getattr(thinking_model, "state", None)):
            raise TypeError("thinking_model must expose state()")
        store = getattr(thinking_model, "store", None)
        if not callable(getattr(store, "events", None)) or not callable(getattr(store, "append", None)):
            raise TypeError("thinking_model.store must expose events() and append()")
        self.model = thinking_model
        self.nemoy_append = nemoy_append
        self.clock = clock

    def _find(self, choice_id: str) -> dict | None:
        for event in self.model.store.events():
            if event.get("kind") == "USE_HUMAN_REVIEW_DECISION" and event.get("payload", {}).get("choice_id") == choice_id:
                return event
        return None

    def __call__(self, receipt: dict) -> dict:
        # Canonical TZ §6.2 path. Keep the HumanChoice envelope intact and
        # never translate its action vocabulary into the legacy APPROVE/EDIT set.
        canonical_event = receipt.get("event") if isinstance(receipt, dict) else None
        if isinstance(canonical_event, dict):
            choice_id = canonical_event.get("choice_id")
            if not isinstance(choice_id, str) or not choice_id:
                raise HumanChoiceGatewayError("canonical event requires choice_id")
            actor_ref = canonical_event.get("actor_ref")
            if not isinstance(actor_ref, str) or not actor_ref.startswith("person:"):
                raise HumanChoiceGatewayError("canonical event must carry authenticated person actor_ref")
            decision_hash = _canonical_hash(canonical_event)
            event = self._find(choice_id)
            payload = {
                "choice_id": choice_id,
                "schema": canonical_event.get("schema"),
                "review_id": canonical_event.get("review_id"),
                "review_revision": canonical_event.get("review_revision"),
                "run_id": canonical_event.get("run_id"),
                "source_evidence_id": canonical_event.get("source_evidence_id"),
                "source_sha256": canonical_event.get("source_sha256"),
                "candidate_id": canonical_event.get("candidate_id"),
                "candidate_sha256": canonical_event.get("candidate_sha256"),
                "action": canonical_event.get("action"),
                "actor_ref": actor_ref,
                "context_refs": canonical_event.get("context_refs"),
                "rationale": canonical_event.get("rationale"),
                "idempotency_key": canonical_event.get("idempotency_key"),
                "occurred_at": canonical_event.get("occurred_at"),
                "decision_sha256": decision_hash,
                "origin": "USE/CanonicalHumanChoiceIngress",
                "human_action_is_not_model_inference": True,
            }
            if event is None:
                event = self.model.store.append("USE_HUMAN_REVIEW_DECISION", payload)
            elif event.get("payload", {}).get("decision_sha256") != decision_hash:
                raise HumanChoiceGatewayError("choice_id already exists with different canonical event content")
            if self.nemoy_append is not None:
                witness = self.nemoy_append({
                    "choice_id": choice_id,
                    "decision_sha256": decision_hash,
                    "discipline_event_id": event.get("event_id"),
                    "discipline_event_hash": event.get("hash"),
                    "actor_ref": actor_ref,
                    "action": canonical_event.get("action"),
                    "review_id": canonical_event.get("review_id"),
                    "review_revision": canonical_event.get("review_revision"),
                    "run_id": canonical_event.get("run_id"),
                    "truth_attested": False,
                }, choice_id)
            else:
                from integrations.nemoy_svidetel import append_to_nemoy, _utc_now
                state = self.model.state()
                witness = append_to_nemoy({
                    **state,
                    "choice_id": choice_id,
                    "human_choice": canonical_event,
                    "discipline_event_id": event.get("event_id"),
                    "discipline_event_hash": event.get("hash"),
                    "ledger_head": event.get("hash") or state.get("ledger_head"),
                }, choice_id, _utc_now())
            if not isinstance(witness, dict) or witness.get("truth_attested") is True:
                raise HumanChoiceGatewayError("Nemoy witness missing or incorrectly truth-attested")
            return {
                "choice_id": choice_id,
                "discipline_ref": f"discipline-event:{event.get('event_id')}",
                "discipline_event_id": event.get("event_id"),
                "discipline_event_hash": event.get("hash"),
                "nemoy_witness": witness,
            }

        choice_id = receipt.get("choice_id")
        if not isinstance(choice_id, str) or not choice_id:
            raise HumanChoiceGatewayError("receipt requires choice_id")
        if receipt.get("actor", "").startswith("human:") is False:
            raise HumanChoiceGatewayError("only an authenticated human decision can be synchronized")
        if receipt.get("d_sync_status") not in {"PENDING_D_SYNC", "NOT_CONFIGURED"}:
            raise HumanChoiceGatewayError("unexpected pre-sync state")

        spec = {
            "choice_id": choice_id,
            "package_sha256": receipt.get("package_sha256"),
            "revision": receipt.get("revision"),
            "action": receipt.get("action"),
            "actor": receipt.get("actor"),
            "payload_sha256": receipt.get("payload_sha256"),
            "edited_text_sha256": receipt.get("edited_text_sha256"),
            "received_at": receipt.get("received_at"),
        }
        if not all(spec.get(k) is not None for k in ("package_sha256", "revision", "action", "actor")):
            raise HumanChoiceGatewayError("decision receipt is missing required lineage fields")
        spec["decision_sha256"] = _canonical_hash(spec)

        event = self._find(choice_id)
        if event is None:
            event = self.model.store.append("USE_HUMAN_REVIEW_DECISION", {
                **spec,
                "origin": "USE/ReviewDecisionIngress",
                "human_action_is_not_model_inference": True,
            })
        elif event.get("payload", {}).get("decision_sha256") != spec["decision_sha256"]:
            raise HumanChoiceGatewayError("choice_id already exists with different decision content")

        # A stable witness finding_id makes retries idempotent at the Nemoy peer.
        if self.nemoy_append is not None:
            witness = self.nemoy_append({
                "choice_id": choice_id,
                "decision_sha256": spec["decision_sha256"],
                "discipline_event_id": event.get("event_id"),
                "discipline_event_hash": event.get("hash"),
                "actor": spec["actor"],
                "action": spec["action"],
                "package_sha256": spec["package_sha256"],
                "revision": spec["revision"],
                "truth_attested": False,
            }, choice_id)
        else:
            from integrations.nemoy_svidetel import append_to_nemoy, _utc_now
            state = self.model.state()
            semantic_state = {
                **state,
                "choice_id": choice_id,
                "human_choice": spec,
                "discipline_event_id": event.get("event_id"),
                "discipline_event_hash": event.get("hash"),
                "ledger_head": event.get("hash") or state.get("ledger_head"),
            }
            witness = append_to_nemoy(semantic_state, choice_id, _utc_now())

        if not isinstance(witness, dict):
            raise HumanChoiceGatewayError("Nemoy did not return a verifiable witness receipt")
        if witness.get("truth_attested") is True:
            raise HumanChoiceGatewayError("Nemoy witness must not be represented as truth attestation")
        return {
            "discipline_ref": f"discipline-event:{event.get('event_id')}",
            "discipline_event_id": event.get("event_id"),
            "discipline_event_hash": event.get("hash"),
            "choice_id": choice_id,
            "nemoy_witness": witness,
        }
