"""Guard the presence-first and non-self-circular inquiry law.

These are documentation/mandate integrity checks. They do not claim to
automatically prove independence of arbitrary evidence graphs; runtime
provenance validators require their own executable implementation and tests.
"""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
LAW = ROOT / "projects" / "USE" / "LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md"
AGENTS = ROOT / "AGENTS.md"
MISSION = ROOT / "projects" / "USE" / "SEMANTIC_CORE_MISSION.md"
ARCHITECTURE = ROOT / "projects" / "USE" / "SEMANTIC_CORE_ARCHITECTURE.md"
README = ROOT / "README.md"
COVERAGE_SCHEMA = ROOT / "projects" / "USE" / "schemas" / "presence-coverage-manifest.schema.json"


def read(path: Path) -> str:
    assert path.is_file(), f"Required mandate file is missing: {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


def test_canonical_law_exists_and_is_not_empty() -> None:
    assert read(LAW).strip()


def test_agents_require_the_law_before_investigation() -> None:
    agents = read(AGENTS)
    assert "LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md" in agents
    assert "Закон наличия и незамыкания на себя" in agents
    assert "NOT_CHECKED" in agents
    assert "не подтверждать себя собой" in agents


def test_semantic_core_mission_binds_the_law() -> None:
    mission = read(MISSION)
    assert "LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md" in mission
    assert "Presence-first rule" in mission
    assert "Non-self-circular inquiry" in mission
    assert "self-confirmation" in mission


def test_architecture_binds_the_law_to_all_system_nodes() -> None:
    architecture = read(ARCHITECTURE)
    assert "LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md" in architecture
    assert "PRESENT_UNCONNECTED" in architecture
    assert "самоописание не считается внешней независимой проверкой" in architecture


def test_readme_exposes_the_law_as_a_canonical_entry_point() -> None:
    assert "LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md" in read(README)


def test_law_distinguishes_not_checked_from_absence() -> None:
    law = read(LAW)
    for status in ("PRESENT", "PRESENT_CONNECTED", "PRESENT_UNCONNECTED", "PARTIAL",
                   "CONFLICTING", "NOT_CHECKED", "NOT_ACCESSIBLE", "UNKNOWN"):
        assert status in law
    assert "не означают ABSENT" in law


def test_law_prevents_self_confirmation_without_banning_self_audit() -> None:
    law = read(LAW)
    assert "Собственная гипотеза агента не является доказательством этой гипотезы" in law
    assert "Самопроверка допустима и необходима" in law
    assert "выдавать самоподтверждение за независимое подтверждение" in law


def test_law_tracks_provenance_and_derived_copies() -> None:
    law = read(LAW)
    for marker in ("HUMAN_ORIGIN", "EXTERNAL_SOURCE", "SYSTEM_OBSERVATION",
                   "MODEL_GENERATED", "DERIVED_FROM", "INDEPENDENCE_UNVERIFIED"):
        assert marker in law
    assert "общим первоисточником" in law


def _valid_coverage_manifest() -> dict:
    return {
        "schema": "presence-coverage-manifest/1",
        "manifest_id": "test-manifest-001",
        "created_at": "2026-12-06T12:00:00Z",
        "snapshot": [{
            "kind": "git_repository",
            "locator": "https://github.com/example/repo",
            "revision": "main@0123456789abcdef",
            "content_sha256": "1" * 64,
        }],
        "snapshot_sha256": "2" * 64,
        "scope": {
            "include": ["**/*.py"],
            "exclude": ["**/.venv/**"],
            "description": "Default-branch tracked Python files in this repository snapshot",
            "max_depth": None,
        },
        "method": {
            "tool": "git tree API",
            "tool_version": "1",
            "operation": "git_tree_walk",
            "api_version": "2022-11-28",
        },
        "search": {
            "queries": ["zamer4.py", "svidetel.py"],
            "filters": ["default branch", "recursive tree"],
        },
        "completeness": {
            "scope_exhausted": True,
            "pagination_complete": True,
            "tree_truncated": False,
            "not_checked": [],
            "not_accessible": [],
            "known_exclusions": ["local working trees are outside this snapshot"],
        },
        "results": [{
            "locator": "repo tree",
            "status": "NOT_FOUND_IN_SCOPE",
            "evidence_ref": "tree-sha",
            "content_sha256": None,
            "note": "No matching path in this fully traversed default-branch tree",
        }],
        "overall_status": "NOT_FOUND_WITHIN_SCOPE",
        "limitations": ["This does not prove absence from other branches or local clones."],
        "manifest_sha256": "3" * 64,
    }


def test_law_separates_presence_from_truth_and_source_reliability() -> None:
    law = read(LAW)
    assert "Наличие не равно истинности" in law
    assert "Надёжность источника и поддержка утверждения — отдельные оценки" in law
    assert "SUPPORTED_IN_SCOPE" in law
    assert "UNASSESSED" in law
    assert "что могло бы его опровергнуть" in law or "какое наблюдение или контрпример могло бы его опровергнуть" in law


def test_law_does_not_hardcode_a_universal_effective_judge_count() -> None:
    law = read(LAW)
    assert "Не переносить опубликованное значение эффективного числа судей" in law
    assert "корреляций ошибок" in law
    assert "CONSISTENT_WITNESSES" in law
    assert "n_eff = N² * mean(var_i) / sum(Cov_ij)" in law


def test_presence_coverage_schema_is_valid_and_has_no_global_absent_verdict() -> None:
    schema = json.loads(read(COVERAGE_SCHEMA))
    jsonschema.Draft202012Validator.check_schema(schema)
    statuses = schema["properties"]["overall_status"]["enum"]
    assert "NOT_FOUND_WITHIN_SCOPE" in statuses
    assert "ABSENT" not in statuses


def test_coverage_manifest_requires_complete_scope_for_not_found() -> None:
    schema = json.loads(read(COVERAGE_SCHEMA))
    validator = jsonschema.Draft202012Validator(schema)
    manifest = _valid_coverage_manifest()
    validator.validate(manifest)

    incomplete = _valid_coverage_manifest()
    incomplete["completeness"]["pagination_complete"] = False
    assert list(validator.iter_errors(incomplete))

    truncated = _valid_coverage_manifest()
    truncated["completeness"]["tree_truncated"] = True
    assert list(validator.iter_errors(truncated))

    inaccessible = _valid_coverage_manifest()
    inaccessible["completeness"]["not_accessible"] = ["private repository"]
    assert list(validator.iter_errors(inaccessible))


def test_coverage_manifest_rejects_global_absence_language() -> None:
    schema = json.loads(read(COVERAGE_SCHEMA))
    validator = jsonschema.Draft202012Validator(schema)
    manifest = _valid_coverage_manifest()
    manifest["overall_status"] = "ABSENT"
    assert list(validator.iter_errors(manifest))

def test_not_found_manifest_rejects_found_or_missing_result_evidence() -> None:
    schema = json.loads(read(COVERAGE_SCHEMA))
    validator = jsonschema.Draft202012Validator(schema)

    contradictory = _valid_coverage_manifest()
    contradictory["results"][0]["status"] = "FOUND"
    assert list(validator.iter_errors(contradictory))

    missing_results = _valid_coverage_manifest()
    missing_results["results"] = []
    assert list(validator.iter_errors(missing_results))

    missing_evidence = _valid_coverage_manifest()
    missing_evidence["results"][0]["evidence_ref"] = None
    assert list(validator.iter_errors(missing_evidence))

    partial = _valid_coverage_manifest()
    partial["overall_status"] = "PARTIAL"
    partial["results"].append({
        "locator": "another query",
        "status": "FOUND",
        "evidence_ref": "found-object-ref",
        "content_sha256": None,
        "note": "A found item makes the aggregate result partial, not not-found.",
    })
    assert list(validator.iter_errors(partial))

