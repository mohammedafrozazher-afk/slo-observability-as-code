# slo-observability-as-code

Define service level objectives (SLOs) once in YAML. Generate everything else from them:

- **Prometheus recording rules** for the error ratio over 7 windows (5m to 3d)
- **Multi-window, multi-burn-rate alerts** that page on fast budget burn and open tickets on slow burn
- **A Grafana dashboard** with SLI, error budget remaining and burn rate per SLO
- **Runbook links** on every alert, with a test that fails if a runbook is missing

A `docker-compose` stack (demo service + Prometheus + Grafana) runs it all locally, and the demo service can be told to fail or slow down so you can watch an SLO burn and the alerts fire.

## Why burn-rate alerts

Alerting on "error rate > 1%" either pages too often or too late. Burn-rate alerts ask a better question: *at this rate, how soon will we run out of error budget?*

| Severity | Long window | Short window | Burn rate | Budget spent when it fires |
| --- | --- | --- | --- | --- |
| page | 1h | 5m | 14.4x | ~2% |
| page | 6h | 30m | 6x | ~5% |
| ticket | 1d | 2h | 3x | ~10% |
| ticket | 3d | 6h | 1x | ~10% |

Both windows must be burning, so alerts fire fast for real incidents and clear quickly after recovery. This follows the approach in Google's *SRE Workbook*, chapter "Alerting on SLOs".

## Define an SLO

```yaml
service: checkout
slos:
  - name: availability
    objective: 0.999        # 99.9% -> ~43 min of budget per 30 days
    good:  sum(rate(http_requests_total{service="checkout",code!~"5.."}[{{window}}]))
    total: sum(rate(http_requests_total{service="checkout"}[{{window}}]))
  - name: latency
    objective: 0.99         # 99% of requests under 300 ms
    good:  sum(rate(http_request_duration_seconds_bucket{service="checkout",le="0.3"}[{{window}}]))
    total: sum(rate(http_request_duration_seconds_count{service="checkout"}[{{window}}]))
```

## Generate

```bash
pip install -e ".[dev]"
python -m slo_gen          # writes generated/prometheus/*.yaml and generated/grafana/*.json
python -m slo_gen --check  # CI: fails if generated/ is stale
pytest -q
```

Generated alert (excerpt):

```yaml
- alert: CheckoutAvailabilityBudgetBurn1h
  expr: slo:checkout_availability:error_ratio_1h > 0.0144 and slo:checkout_availability:error_ratio_5m > 0.0144
  for: 2m
  labels: {service: checkout, slo: availability, severity: page}
  annotations:
    runbook_url: .../runbooks/checkout-availability.md
```

## Run the stack

```bash
docker compose up
```

- Grafana: http://localhost:3000 → folder **SLOs** → *SLOs — checkout*
- Prometheus alerts: http://localhost:9090/alerts
- Demo metrics: http://localhost:8000/metrics

Make it burn:

```bash
curl "localhost:8000/chaos?error_rate=0.05"   # 5% errors: fast burn, page-level alert within minutes
curl "localhost:8000/chaos?slow_rate=0.2"     # 20% slow requests: latency SLO burns
curl "localhost:8000/chaos?error_rate=0.001&slow_rate=0.005"   # back to normal
```

## CI

- Unit tests for rule and dashboard generation
- Staleness check: generated files must match `slos/`
- `promtool check rules` validates the generated Prometheus rules

## Layout

```
slos/                      SLO definitions (the only files you edit)
slo_gen/                   generator: rules.py, dashboard.py
generated/                 committed output, checked in CI
runbooks/                  one runbook per SLO, linked from alerts
demo/app.py                demo service with /metrics and /chaos (standard library only)
prometheus/, grafana/      local stack config
```

## Notes

The dashboard's SLI and budget panels use the 3-day window to stay responsive in a demo; in production you would add 30-day recording rules for the compliance view. This is a learning and demonstration project.

## License

MIT
