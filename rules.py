"""Build Prometheus recording rules and multi-window, multi-burn-rate alerts.

Burn rate = how fast the error budget is being spent. A burn rate of 1 spends
exactly the whole budget over the SLO window. The alert table follows the
approach in Google's SRE Workbook ("Alerting on SLOs"): page on fast burns,
open a ticket on slow burns, and require both a long and a short window to be
burning so alerts fire quickly and clear quickly.
"""

from __future__ import annotations

from dataclasses import dataclass

WINDOWS = ["5m", "30m", "1h", "2h", "6h", "1d", "3d"]


@dataclass(frozen=True)
class BurnAlert:
    severity: str
    long_window: str
    short_window: str
    burn_rate: float
    budget_spent: str  # share of a 30-day budget spent by the time it fires


BURN_ALERTS = [
    BurnAlert("page", "1h", "5m", 14.4, "2%"),
    BurnAlert("page", "6h", "30m", 6.0, "5%"),
    BurnAlert("ticket", "1d", "2h", 3.0, "10%"),
    BurnAlert("ticket", "3d", "6h", 1.0, "10%"),
]


def error_ratio_record(service: str, slo_name: str, window: str) -> str:
    return f"slo:{service}_{slo_name}:error_ratio_{window}"


def build_rules(spec: dict) -> dict:
    service = spec["service"]
    groups = []
    for slo in spec["slos"]:
        name, objective = slo["name"], float(slo["objective"])
        if not 0 < objective < 1:
            raise ValueError(f"{name}: objective must be between 0 and 1, got {objective}")
        budget = 1 - objective
        labels = {"service": service, "slo": name}

        recording = [
            {
                "record": error_ratio_record(service, name, w),
                "expr": f"1 - (({_fill(slo['good'], w)}) / ({_fill(slo['total'], w)}))",
                "labels": labels,
            }
            for w in WINDOWS
        ]

        alerts = []
        for a in BURN_ALERTS:
            threshold = round(a.burn_rate * budget, 6)
            long_r = error_ratio_record(service, name, a.long_window)
            short_r = error_ratio_record(service, name, a.short_window)
            alert_name = f"{_camel(service)}{_camel(name)}BudgetBurn{a.long_window}"
            alerts.append({
                "alert": alert_name,
                "expr": f"{long_r} > {threshold} and {short_r} > {threshold}",
                "for": "2m" if a.severity == "page" else "15m",
                "labels": {**labels, "severity": a.severity, "burn_rate": str(a.burn_rate)},
                "annotations": {
                    "summary": f"{service} {name} SLO is burning error budget {a.burn_rate}x too fast",
                    "description": (
                        f"Error ratio over {a.long_window} and {a.short_window} is above {threshold:.2%} "
                        f"(objective {objective:.2%}). At this rate about {a.budget_spent} of the 30-day "
                        f"budget is gone by the time this fires."
                    ),
                    "runbook_url": f"{spec.get('runbook_base', '')}/{service}-{name}.md",
                },
            })

        groups.append({"name": f"slo-{service}-{name}-recording", "interval": "30s", "rules": recording})
        groups.append({"name": f"slo-{service}-{name}-alerts", "rules": alerts})
    return {"groups": groups}


def _fill(query: str, window: str) -> str:
    return query.replace("{{window}}", window).strip()


def _camel(text: str) -> str:
    return "".join(part.capitalize() for part in text.replace("-", "_").split("_"))
