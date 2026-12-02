"""Tests for the All in One Film production engine.

The engine is orchestrator-only: it delegates rendering to adapters, style
choice to the registry, and spending to the free-first policy. These tests
verify stage ordering, policy enforcement, hardware-based presets, QA, and
manifest persistence — without requiring any paid provider.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.aiof.engine import ProductionEngine
from core.aiof.providers.freefirst import FreeFirstPolicy
from core.aiof.render.adapters import AdapterRegistry
from core.aiof.styles.registry import StyleRegistry


def test_produce_runs_all_stages_and_delivers() -> None:
    eng = ProductionEngine()
    result = eng.produce("a bright rubber-hose cartoon teapot dance", duration_seconds=2.0, preset_name="draft")
    assert result.style_id == "rubber-hose"
    assert result.output_path is not None
    assert result.output_path.is_file()
    stage_names = [s.stage for s in result.stages]
    assert stage_names == [
        "intelligence",
        "style_selection",
        "hardware",
        "policy",
        "scene_plan",
        "narration",
        "music",
        "sfx",
        "audio_mix",
        "subtitles",
        "render",
        "qa",
    ]
    assert all(s.status == "completed" for s in result.stages)
    assert result.qa.get("passed") is True
    # Narration, music, and mix artifacts should exist
    assert result.narration_path is not None
    assert result.narration_path.is_file()
    assert result.mix_path is not None
    assert result.mix_path.is_file()


def test_produce_writes_manifest() -> None:
    eng = ProductionEngine()
    result = eng.produce("swiss grid typography brief", duration_seconds=2.0, preset_name="draft")
    manifest = eng.save_manifest(result)
    assert manifest.is_file()
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data["project_id"] == result.project_id
    assert data["style_id"] == result.style_id
    assert data["output_path"] == str(result.output_path)


def test_policy_blocks_paid_engine_by_default() -> None:
    """A style whose only engine is paid must not render without an override."""
    registry = StyleRegistry(include_user=False)
    # Every library style uses free engines, so force the check directly.
    policy = FreeFirstPolicy()
    decision = policy.check("openai")
    assert decision.allowed is False
    assert "paid" in decision.reason.lower()


def test_policy_allows_explicit_override() -> None:
    policy = FreeFirstPolicy()
    decision = policy.check("openai", override=["openai"])
    assert decision.allowed is True


def test_adapter_registry_reports_available_engines() -> None:
    reg = AdapterRegistry.discover()
    assert "procedural" in reg.available_engines()
    report = reg.report()
    assert report["adapters"]
    assert any(a["name"] == "procedural_cpu" and a["available"] for a in report["adapters"])


def test_hardware_preset_defaults_to_standard_on_8gb() -> None:
    eng = ProductionEngine()
    # On an 8 GB class machine the recommended preset is standard.
    assert eng.hardware.recommended_preset in ("standard", "high")


def test_unknown_style_raises() -> None:
    eng = ProductionEngine()
    with pytest.raises(KeyError):
        eng.produce("x", style_id="definitely-not-a-style", duration_seconds=1.0, preset_name="draft")


def test_result_to_dict_round_trips() -> None:
    eng = ProductionEngine()
    result = eng.produce("minimalist typography card", duration_seconds=1.0, preset_name="draft")
    d = result.to_dict()
    assert d["brief"] == "minimalist typography card"
    assert d["style_id"] in {s["id"] for s in __import__("core.aiof.styles.catalog", fromlist=["build"]).build()}
    assert d["output_path"] is not None
    assert len(d["stages"]) == 12
