<a id="ciclo-v0015--beta-cerrada-por-invitación"></a>
# v0.0.15 Cycle — Closed Beta by Invitation

**Status on 26 December 2026.** Graded assertion assessments are implemented and tested locally for the v0.0.15 cycle. Deployed acceptance remains open. See the [work log](../working.md).

`version.md` serves as the sheet for the next cycle. The consolidated v0.0.14 software sheet is archived in [releases/v0.0.14.md](releases/v0.0.14.md); its operational acceptance criteria remain pending there. The [catalog](releases.md) distinguishes documentation closure from Git publication and deployment.

The planned v0.0.15 scope is a beta for up to two invited organizations, subject to the identity, isolation, quota, recovery, and access gates in the [backlog](backlog.md) and [roadmap](next_releases.md#v0015---beta-closed-by-invitation). This documentation change does not authorize removing mTLS or admitting customers.

The proposed evaluation will measure evidence usefulness and sufficiency, justification grounding, additional searches, time per task, cost, and latency. Comparison with manual research and an LLM with Internet access requires a protocol and reviewed data. No savings or superiority have been demonstrated.

Outstanding v0.0.14 development work—physical FULL retention, viewer, F01-C, models, and expanded campaigns—remains in the backlog. It does not become a new prod blocker.

## End-to-end factual validation improvement and review

**Proposed on 30 December 2026.** The priority is to maximize the share of verifiable claims that receive a correct TRUE or FALSE decision backed by independent evidence. Keep UNKNOWN when admissible evidence is insufficient or conflicting. Evaluate the entire path from the submitted text to the final assertion decision.

The kind LIGHT order `31fbc7c5-ef83-40f7-b8f2-840b02817c00` illustrates why each stage needs review. Of 18 completed votes, 15 were UNKNOWN. Six official-only searches delivered no citable context, six LOCAL votes had inadequate material, two TRUE votes lost their only support when the original article was rejected, and one model response reported conflicting figures. Each of the three final TRUE decisions relied on one decisive vote with 25% of the weight. This is a diagnostic case. Its verdicts have not been independently labelled for accuracy.

### Improvement sequence

| Stage | Proposed change | Review evidence |
|---|---|---|
| 1. Generate Assertions | Extract complete, independently testable claims. Preserve the subject, metric, value, unit, denominator, geography, comparison and reference period where applicable. Resolve phrases such as “the same period” only when supported by the article. Separate publication date from observation period and explicit facts from inferences. Check topic, evidence kind, named producer and search hints against the source passage. | Compare input, generated and submitted claims to locate omissions, edits, truncation and invented dates. Check claim recall and context accuracy, including multi-country comparisons and ambiguous periods. |
| 2. Source Router, LOCAL only | Trace discovery, classification, eligibility and ranking for each relevant domain. Reuse the documented producer rule. Verify the relationship against a discovered report and its territorial scope. Recover missing reports with a targeted query when eligible domains only offer generic material. | Measure relevant domain recall and precision against reviewed candidates. Inspect rejection reasons and recovery cost. Test a valid private producer, a page merely mentioning it and partial geographic coverage. Both external strategies bypass the router. |
| 3. Evidence Search, all strategies | Search for the metric and period with and without the claimed value so contrary evidence can surface. Apply the independence checks below before counting sources. Rank passages by subject, metric, scope and period. If the best results are irrelevant, incomplete or excluded, use the remaining search budget to replace them. Preserve each strategy's source restrictions, including official-only. | Record the first stage that lost a useful document, from candidate URL through extraction, ranking and delivery. Measure the share of claims with enough independent passages to confirm **or refute** them. Count empty, irrelevant and excluded results separately. |
| 4. Validator and citation checks | Prefer TRUE when all material parts are supported and FALSE when comparable evidence contradicts a necessary part. Allow complementary passages, equivalent units and justified arithmetic. Distinguish conflicting data from different reporting periods. Require supporting context IDs and recheck admissibility on the server. | Compare raw and effective verdicts. Review missed decisions, unsupported decisions and rejected citations separately. Verify that each cited passage actually supports the stated reasoning. |
| 5. Final review | Trace effective votes through News Handler and the existing consensus policy. Report decisive weight, distinct evidence origins and final correctness together. | Inspect single-vote decisions and agreements based on shared documents. Report any consensus effect separately from generation, retrieval and model effects. |

### Independent evidence

The current [origin contract](../api/common/models/protocol_models.py#L285) carries URL and domain only. [Evidence Search](../api/evidence-search/main.py#L469) can label a different domain independent even when it republishes the input. The [citation check](../api/common/utils/evidence.py#L143) rejects the original after inference. Address this before tuning the validator.

1. Derive a compact content fingerprint from the submitted text, including submissions without a URL. Review version compatibility, cache keys and retention before propagating it. Combine canonical URLs, redirects, text overlap and explicit attribution to detect mirrors, syndication, translations and summaries derived from the submitted story.
2. Exclude original and derived passages from the prompt, evidence targets and accepted citations. Treat uncertain provenance as unresolved and seek a replacement. Trace shared upstream reports to count them once. Preserve an independently produced study cited by the article. Matching figures or a shared domain alone cannot establish copying.
3. Test both missed copies and wrongly excluded independent sources. Include a cross-domain republication, a paraphrase, two outlets citing one study, the underlying study and a separate report with matching figures.

### Evaluation and adoption

1. **Freeze the baseline.** Reuse the [evaluation engine](../tests/evaluation/core/execution.py) and [reports](../tests/evaluation/core/reporting.py). Review the six diagnostic assertions and the seven earlier test claims, then add held-out cases across topics and source types. Label factual truth separately from what each evidence bundle warrants. Keep provisional labels outside accuracy scores until reviewed.
2. **Isolate each change.** Replay saved inputs offline first. Compare generation on identical articles, LOCAL routing on fixed claims and retrieval on fixed candidate sets. For prompt comparisons freeze model, schema, assertion, context and evidence order. Verify the deployed template and bundle hashes. Change one component per comparison and retain paired wins, losses and unresolved cases.
3. **Verify the full path in kind LIGHT.** Use a disposable test identity and a predeclared validation, search, cost and time budget. Count retries and ambiguous attempts. Stop at the first limit. Trace order IDs through terminal closure, record errors and missing votes separately, and remove only campaign resources after retaining redacted results. Report live results separately from replay.
4. **Decide on adoption.** Divide correct independently supported final TRUE/FALSE decisions by all reviewed decidable reference claims, including missed claims and failed attempts in the denominator. Match each reference once. Report TRUE and FALSE separately, precision among decisive answers, justified UNKNOWN on insufficient bundles, unsupported decisions, cost per correct decision and p95 latency. Adopt a change only if held-out coverage improves within budget, decisive precision holds or improves, unsupported decisions do not increase and no known original or derived citation passes. Review regressions and sample size before drawing conclusions.

[Active work log](../working.md) · [v0.0.14 archive](history/working-v0.0.14.md) · [Issues](issues.md).
