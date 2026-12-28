# Security and Secure-by-Design Mapping

**Scope:** Delivery Recovery Assistant (`multi-agent-optimizer`), including the
`delivery_recovery` workflow, read-only tool layer and FastAPI service.
**Evidence reviewed:** 2026-12-28.
**Status:** reference implementation; local bearer-token identity (not enterprise SSO);
synthetic data; not a production security attestation. This document states what is
implemented, what is tested, and what remains open.

## Assets and trust boundaries

| Asset | Boundary / control |
|---|---|
| Project, catalogue, costs, dependencies | Deterministic CPM evaluation is the source of truth (`candidates.py`, `evaluate_recovery`); LLM output can never mutate it |
| LLM provider credentials | Environment only; secret loader reads allowed keys; tokens and provider secrets are never written to traces (`exporters.py::_SECRET_KEYS`, `test_phase2_tracing.py::test_trace_does_not_contain_provider_secrets`) |
| Tool interface | Allowlisted read-only tools only: `get_schedule_facts`, `compare_candidates`, `explain_constraint`; typed Pydantic args with `extra="forbid"` (`src/delivery_recovery/workflow/tools.py`) |
| API identity | Server-validated bearer tokens mapped to roles and project ids (`api/identity.py`); browser-supplied actor/role fields are ignored |
| Approval state | Manager approval is version-bound and recorded as an immutable revision; idempotent replay; approval does not mutate external projects (`approvals.py`, `tests/test_phase3_decisions.py`) |
| Traces | Local `TraceRecorder` with `_sanitize()` for secret-like keys; disabled-by-default LangSmith export seam |

## OWASP Top 10 for LLM Applications (2025)

| ID | Risk | Status | Implemented control / evidence | Residual gap |
|---|---|---|---|---|
| LLM01 | Prompt Injection | **Partial / contained** | System prompt says deterministic facts are authoritative; tools are allowlisted and read-only; unknown/forbidden tool calls fail closed (`test_phase2_tools.py::test_forbidden_tool_fails_closed`, `test_phase2_workflow.py::test_forbidden_tool_is_rejected_and_never_mutates_domain_facts`); provider failure cannot alter scheduling facts (`test_m02_resilience.py`) | No dedicated input-injection classifier; impact is limited because no write tool exists and all outputs are validated against deterministic facts |
| LLM02 | Sensitive Information Disclosure | **Partial** | Secrets loader only reads allowed keys without executing values (`test_phase2_live_runner.py`); trace exporter strips secret-named keys recursively (`test_phase2_langsmith_export.py::test_sanitisation_recurses_through_lists`); bearer tokens are server-side and not embedded in the frontend (`api/identity.py`) | Prompt text and incident/project descriptions may still be present in local traces; no PII redaction; no secret-manager integration |
| LLM03 | Supply Chain | **Partial** | Lock files pinned per phase (`requirements/phase*-py*.lock`); dependencies declared in `pyproject.toml` | No SBOM or image signing; historical container scans had residual findings and are not a current attestation (README "Limits and roadmap") |
| LLM04 | Data and Model Poisoning | **Partial** | Domain facts are recomputed from typed inputs; LLM explanations are validated against the authoritative evaluation (`validate_explanation`); invalid output falls back to deterministic explanation (`test_phase2_workflow.py`, `test_phase2_explanation_integrity.py`) | Upstream model/provider trust is not independently verified; no training data (fine-tuning is out of scope) |
| LLM05 | Improper Output Handling | **Mitigated** | Output must parse as the Pydantic `Explanation` schema and pass semantic validation; a single repair is allowed, then deterministic fallback; prose is rendered from verified facts; no free-form tool output is executed (`graph.py`, `validation.py`) | The explanation text is still human-readable prose; downstream consumers should treat it as untrusted text |
| LLM06 | Excessive Agency | **Mitigated** | **No mutating tool exists** (`tools.py` docstring; `tests/test_phase2_tools.py::test_tool_registry_is_read_only`); arguments are validated; unknown tools are rejected with `TOOL_NOT_ALLOWED`; approval is a separate version-bound manager decision, not an automatic action; API requires authentication and project access (`tests/test_phase3_api.py::test_runs_require_authentication_and_project_access`) | Local bearer-token reference identity only — no enterprise SSO/federation; approval is recorded in the app DB and does not mutate an external project by design |
| LLM07 | System Prompt Leakage | **Partial** | System prompt contains no credentials or secrets | No prompt-leakage test or output filter; model could repeat prompt text if prompted |
| LLM08 | Vector and Embedding Weaknesses | **N/A** | This implementation does not use a vector store or embeddings | Not applicable in this repo |
| LLM09 | Misinformation | **Mitigated** | Facts are deterministic and authoritative; model output is checked against the evaluation; semantic-invalid drafts are repaired at most once then replaced with a deterministic explanation (`test_phase2_workflow.py::test_semantic_invalid_facts_repair_then_fall_back`, `test_phase2_explanation_integrity.py`); visible provider fallback | Provider summary text is never copied into the result; model quality still varies but cannot change facts |
| LLM10 | Unbounded Consumption | **Mitigated** | Workflow budgets for steps, tool calls, tokens, transport attempts and wall-clock time; token reservation before admission; cumulative tool budget; circuit breaker; bounded retries (`test_phase2_workflow.py::test_execution_step_limit_stops_repeated_tool_calls`, `test_token_budget_stops_before_final_explanation`, `test_transport_attempts_are_bounded_across_retries`, `test_phase2_live_budget.py`) | No per-tenant billing quota or external rate limiter in this reference build |

## Additional secure-by-design controls

- **Authentication / authorisation:** bearer tokens resolved server-side (`api/identity.py`); missing/unknown token → 401; role checks for manager decisions (`tests/test_phase3_identity.py`, `tests/test_phase3_decisions.py`).
- **Idempotency and integrity:** project/version/catalogue inputs are bound to a run; revisions are immutable and replay is idempotent; pending approvals survive a real process restart (`test_phase3_process_restart.py`, `test_phase3_durability.py`).
- **Durable pending-decision limits:** pending retention limit enforced (`test_phase3_store_paths.py`); queue admission limits tested (`test_phase3_api.py`).
- **Frozen rules:** forbidden pairs and deterministic candidate policy are never relaxed to satisfy a request (`test_delivery_recovery_candidates.py`).
- **Bounded graph:** conditional graph loops terminate through iteration limits and tool budgets; provider failures degrade visibly.

## NIST AI RMF 1.0 alignment (informative)

| Function | Evidence |
|---|---|
| GOVERN | Version-bound manager approval with audit/revision records; documented limits and scope in README/docs/portfolio |
| MAP | This threat model; deterministic facts vs model output boundary; allowlisted tool inventory |
| MEASURE | Full offline test suite; provider-failure matrix; idempotency, restart and budget tests; deterministic candidate recomputation |
| MANAGE | Read-only tools, fail-closed tool rejection, validated output with one repair then deterministic fallback, budgets/timeouts, approval records |

## ISO/IEC 27001:2022 alignment pointers (not certified)

Informative pointers: **A.5.15** access control (bearer tokens, roles, project ids), **A.5.24/A.5.25** incident management and assessment (bounded failures, audit events), **A.8.8** vulnerability management (lock files; historical scans not a current attestation), **A.8.15/A.8.16** logging and monitoring (trace spans, sanitised attributes), **A.8.25/A.8.31** secure development and separation (deterministic tests, CI).

## Known gaps and next steps

1. Replace local bearer demo identity with enterprise SSO/OIDC and scoped service credentials.
2. Add SBOM, dependency and container image scanning as a current CI gate; document any residual findings.
3. Add PII/content redaction for prompt and incident metadata before traces are exported.
4. Add an explicit prompt-injection evaluation set and output-filter documentation for LLM07.
5. Run PostgreSQL/HA/load work listed in the README roadmap before any production claim.
