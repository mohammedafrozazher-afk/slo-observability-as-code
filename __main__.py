"""Generate rules and dashboards for every file in slos/.

    python -m slo_gen            # write to generated/
    python -m slo_gen --check    # fail if generated/ is out of date (used in CI)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from .dashboard import build_dashboard
from .rules import build_rules


class _NoAliasDumper(yaml.SafeDumper):
    """Write plain YAML without &anchors, so the rules read clearly in code review."""

    def ignore_aliases(self, data):
        return True


def render(slo_dir: Path) -> dict[str, str]:
    outputs = {}
    for path in sorted(slo_dir.glob("*.yaml")):
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))
        service = spec["service"]
        header = f"# GENERATED from slos/{path.name} by slo_gen. Do not edit by hand.\n"
        outputs[f"prometheus/{service}-slo-rules.yaml"] = header + yaml.dump(
            build_rules(spec), Dumper=_NoAliasDumper, sort_keys=False, width=200)
        outputs[f"grafana/{service}-slo-dashboard.json"] = json.dumps(build_dashboard(spec), indent=2) + "\n"
    return outputs


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--slos", default="slos")
    parser.add_argument("--out", default="generated")
    parser.add_argument("--check", action="store_true", help="fail if generated files are stale")
    args = parser.parse_args(argv)

    out = Path(args.out)
    stale = []
    for rel, content in render(Path(args.slos)).items():
        target = out / rel
        if args.check:
            if not target.exists() or target.read_text(encoding="utf-8") != content:
                stale.append(str(target))
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        print(f"wrote {target}")

    if stale:
        print("Generated files are out of date. Run `python -m slo_gen`:\n  " + "\n  ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
