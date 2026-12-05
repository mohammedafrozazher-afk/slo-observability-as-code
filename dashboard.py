"""Build a Grafana dashboard (JSON model) for each service's SLOs."""

from __future__ import annotations

from .rules import error_ratio_record


def _panel(pid, title, kind, expr, x, y, w=8, h=8, unit="percentunit", thresholds=None, legend=None):
    panel = {
        "id": pid,
        "title": title,
        "type": kind,
        "datasource": {"type": "prometheus", "uid": "prometheus"},
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": [{"refId": "A", "expr": expr, "legendFormat": legend or title}],
        "fieldConfig": {"defaults": {"unit": unit}, "overrides": []},
    }
    if thresholds:
        panel["fieldConfig"]["defaults"]["thresholds"] = {
            "mode": "absolute",
            "steps": [{"color": c, "value": v} for v, c in thresholds],
        }
    return panel


def build_dashboard(spec: dict) -> dict:
    service = spec["service"]
    panels, pid, y = [], 1, 0
    for slo in spec["slos"]:
        name, objective = slo["name"], float(slo["objective"])
        budget = 1 - objective
        ratio_30d = f"(1 - {error_ratio_record(service, name, '3d')})"
        panels.append({"id": pid, "type": "row", "title": f"{name} — objective {objective:.2%}",
                       "gridPos": {"x": 0, "y": y, "w": 24, "h": 1}, "collapsed": False})
        pid, y = pid + 1, y + 1
        panels += [
            _panel(pid, f"{name}: SLI (3d)", "stat", ratio_30d, 0, y,
                   thresholds=[(None, "red"), (objective, "green")]),
            _panel(pid + 1, f"{name}: error budget remaining (3d)", "gauge",
                   f"1 - ({error_ratio_record(service, name, '3d')} / {budget})", 8, y,
                   thresholds=[(None, "red"), (0.25, "orange"), (0.5, "green")]),
            _panel(pid + 2, f"{name}: burn rate", "timeseries",
                   f"{error_ratio_record(service, name, '1h')} / {budget}", 16, y,
                   unit="none", thresholds=[(None, "green"), (6, "orange"), (14.4, "red")],
                   legend="burn rate (1h)"),
        ]
        pid, y = pid + 3, y + 8

    return {
        "uid": f"slo-{service}",
        "title": f"SLOs — {service}",
        "tags": ["slo", service, "generated"],
        "timezone": "browser",
        "schemaVersion": 39,
        "refresh": "30s",
        "time": {"from": "now-6h", "to": "now"},
        "panels": panels,
        "annotations": {"list": []},
        "templating": {"list": []},
    }
