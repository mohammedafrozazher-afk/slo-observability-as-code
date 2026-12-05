# Runbook: checkout availability SLO burn

**Alerts:** `CheckoutAvailabilityBudgetBurn1h`, `...6h` (page) · `...1d`, `...3d` (ticket)
**SLO:** 99.9% of checkout requests succeed (non-5xx) over 30 days

## What it means

Checkout is failing more often than the SLO allows. A page means the budget will be gone in hours to days at the current rate; a ticket means a slow leak to fix this week.

| Alert | Burn rate | Budget spent when it fires | Response |
| --- | --- | --- | --- |
| 1h / 5m | 14.4x | ~2% | Page. Act now. |
| 6h / 30m | 6x | ~5% | Page. Act now. |
| 1d / 2h | 3x | ~10% | Ticket. Fix within a working day. |
| 3d / 6h | 1x | ~10% | Ticket. Plan a fix. |

## First 5 minutes

1. Acknowledge the page and open the **SLOs — checkout** dashboard.
2. Check whether a deploy, config change or feature flag went out in the last hour. If so, **roll it back first**, then investigate.
3. Check if errors are from one dependency (fraud scoring, payment processor, database). Look at error codes and the failing route.
4. Check whether a planned load test or chaos experiment is running (look for `X-Synthetic-Test` traffic and the experiment audit log). If so, stop it.

## Mitigate

- Roll back the last change.
- Fail over or shed load from the failing dependency; turn on fallbacks (for example rules-based approval when fraud scoring is down).
- Scale out if errors come from saturation (connection pools, CPU, queue depth).

## After

- Note how much error budget was spent.
- Open a post-incident review using the template in the resilience playbook.
- If the budget is exhausted, freeze risky releases until it recovers, per the error budget policy.
