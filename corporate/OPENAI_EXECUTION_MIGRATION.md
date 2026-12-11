# GPT-5 Mini configuration migration

Apply after owner approval and deployment of this branch. Use the existing authenticated Corporate model registry and Owner Approvals. There is no automatic migration, network request, or schema change.

1. Confirm the running commit and that paid AI, automatic scheduling and social publishing remain off. Record the existing non-secret settings for the `openai:gpt-5-mini` row and retain a recoverable Corporate database backup. Confirm the global monthly, daily and per-request caps are $15, $1 and $0.10. Leave those caps and executive assignments alone.
2. Update the existing row using **Provider = OpenAI** and **Exact provider ID = gpt-5-mini**. Preserve its display name, tier and enabled state. Check exact model access through the existing non-generation verification action. Record availability and the pricing verification timestamp only after checking them. Use the values below.
3. For an enabled entry, use the existing **Owner Approvals** workflow to approve and apply the exact proposal. Verify the same registry key, preserved executive assignments, and the fields below in the refreshed dashboard. A pending request proposal for the old config or request format cannot authorize an execution with the new config.
4. Leave the original uncertain reservation for task `8fa04384532c40638e90c81078880372` intact. Reconcile it through the existing usage controls only with attributable provider evidence. A balance reading alone does not establish the charge for the task. Applying this model update never retries the task.

| Field | Value |
| --- | ---: |
| Context limit | 8192 |
| Input limit | 3000 |
| Output limit | 2000 |
| Thinking limit | 2000 |
| Input rate | 250 |
| Cached input rate | 25 |
| Output rate | 2000 |
| Thinking rate | 2000 |

The registry rate unit is milli-USD per million tokens. These settings reserve at most **4,750 micro-USD** (USD 0.00475) before a GPT-5 Mini request using those rates. The Responses API request uses `reasoning.effort=low` and `max_output_tokens=2000`. The output cap includes both visible and reasoning tokens. The thinking limit represents that shared upper bound in the local registry.

Sources checked December 11, 2026. The official model page lists a 400,000-token context window, a 128,000-token output maximum, and published rates of $0.25 input, $0.025 cached input, and $2.00 output per million tokens. These local limits fit within those model limits. The reasoning guide documents that reasoning uses the output budget and can exhaust it before visible text is returned. At 2,000 output tokens, an incomplete response remains possible and is reported as such.

- https://developers.openai.com/api/docs/models/gpt-5-mini
- https://developers.openai.com/api/docs/guides/reasoning

If reverting, keep the ledger and uncertain reservations. Restore the recorded model settings via the same audited approval path while execution remains disabled. Application rollback does not require a database restore.
