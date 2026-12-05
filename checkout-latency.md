# Runbook: checkout latency SLO burn

**Alerts:** `CheckoutLatencyBudgetBurn1h`, `...6h` (page) · `...1d`, `...3d` (ticket)
**SLO:** 99% of checkout requests complete in under 300 ms over 30 days

## What it means

Too many checkout requests are slower than 300 ms. Slow checkouts lose customers even when nothing returns an error, and latency is often the first sign of a coming outage (pool exhaustion, a slow dependency, a hot database).

## First 5 minutes

1. Acknowledge and open the **SLOs — checkout** dashboard; check the burn-rate panel.
2. Look for a recent deploy, config change or traffic spike. Roll back recent changes first.
3. Find the slow hop: trace a slow request through APM (for example Dynatrace or OpenTelemetry traces) and check dependency latency.
4. Check saturation: CPU, memory, connection pool usage, thread pools, queue depth, database locks.

## Mitigate

- Roll back the last change.
- Tighten timeouts on the slow dependency and use its fallback, so one slow call does not hold the whole request.
- Scale out or shed non-critical work (batch jobs, reports) away from the checkout path.

## After

- Record budget spent and the root cause.
- If a dependency caused it, add a chaos experiment that injects that latency, so the fix stays tested.
