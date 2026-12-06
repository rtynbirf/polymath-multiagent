"""Guard the presence-first and non-self-circular inquiry law.

These are documentation/mandate integrity checks. They do not claim to
automatically prove independence of arbitrary evidence graphs; runtime
provenance validators require their own executable implementation and tests.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAW = ROOT / "projects" / "USE" / "LAW_OF_EXISTENCE_AND_NON_SELF_CIRCULAR_INQUIRY.md"
AGENTS = ROOT / "AGENTS.md"
MISSION = ROOT / "projects" / "USE" / "SEMANTIC_CORE_MISSION.md"
ARCHITECTURE = ROOT / "projects" / "USE" / "SEMANTIC_CORE_ARCHITECTURE.md"
README = ROOT / "README.md"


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
                   "MODEL_GENERATED", "DERIVED_FROM", "INDEPENDENTNESS_UNVERIFIED"):
        assert marker in law
    assert "общим первоисточником" in law
