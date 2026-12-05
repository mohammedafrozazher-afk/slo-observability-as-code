import json
from pathlib import Path

import pytest
import yaml

from slo_gen.__main__ import main, render
from slo_gen.dashboard import build_dashboard
from slo_gen.rules import BURN_ALERTS, WINDOWS, build_rules

SPEC = yaml.safe_load(Path("slos/checkout.yaml").read_text())


def test_recording_rules_cover_every_window():
    rules = build_rules(SPEC)
    recording = [g for g in rules["groups"] if g["name"].endswith("recording")]
    assert len(recording) == len(SPEC["slos"])
    for group in recording:
        records = [r["record"] for r in group["rules"]]
        assert [r.rsplit("_", 1)[1] for r in records] == WINDOWS
        for rule in group["rules"]:
            assert "{{window}}" not in rule["expr"]


def test_burn_rate_thresholds_match_objective():
    rules = build_rules(SPEC)
    alerts = next(g for g in rules["groups"] if g["name"] == "slo-checkout-availability-alerts")["rules"]
    assert len(alerts) == len(BURN_ALERTS)
    page_1h = alerts[0]
    # 14.4 x (1 - 0.999) = 0.0144
    assert page_1h["expr"].endswith("> 0.0144")
    assert " and " in page_1h["expr"]  # long AND short window must both burn
    assert page_1h["labels"]["severity"] == "page"
    assert page_1h["annotations"]["runbook_url"].endswith("/checkout-availability.md")


def test_every_alert_has_a_runbook_file():
    for group in build_rules(SPEC)["groups"]:
        for rule in group["rules"]:
            if "alert" in rule:
                name = rule["annotations"]["runbook_url"].rsplit("/", 1)[1]
                assert Path("runbooks", name).exists(), f"missing runbook {name}"


def test_invalid_objective_rejected():
    bad = {**SPEC, "slos": [{**SPEC["slos"][0], "objective": 99.9}]}
    with pytest.raises(ValueError):
        build_rules(bad)


def test_dashboard_has_three_panels_per_slo():
    dash = build_dashboard(SPEC)
    non_rows = [p for p in dash["panels"] if p["type"] != "row"]
    assert len(non_rows) == 3 * len(SPEC["slos"])
    assert len({p["id"] for p in dash["panels"]}) == len(dash["panels"])
    json.dumps(dash)  # serialisable


def test_generated_files_are_up_to_date():
    """CI guard: committed files in generated/ must match the SLO definitions."""
    assert main(["--check"]) == 0


def test_render_outputs_both_artifacts():
    outputs = render(Path("slos"))
    assert set(outputs) == {"prometheus/checkout-slo-rules.yaml", "grafana/checkout-slo-dashboard.json"}
    yaml.safe_load(outputs["prometheus/checkout-slo-rules.yaml"])
