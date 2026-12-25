<a id="motor-de-obtención-de-evidencias-plan-y-bitácora"></a>
# Evidence-gathering engine: plan and work log

**Plan and work log historiica.** Tickets retain their date and configuration, including the old 180 s and evaluation flags. These are not current instructions. The engine is implemented; current configuration, policies and limits are in [Evidence Search](../apis/evidence-search.md), [Source Router](../apis/source-router.md) and [the tab v0.0.14](../../releases/v0.0.14.md).

<a id="objetivo-y-principios"></a>
## Objective and principles

Convert the obtaining of evidence search documents into a generic engine that
can use full text returned by a search engine, download HTTP or a
external extractor of a known URL, according to an explicit policy. All route
should lead to the chunker, ranking, citable contexts, RAG validator,
audit of existing appointments, views and evaluators.

- A snippet / highlight guides the selection; no complete document is presumed.
- `citation_eligible` means context recovered, complete and allowed by the
  politics. It does not mean the authenticity of the web or semantic support for the assertion.
- The local reception moment is not presented as a tracking date for the
  supplier. Unknown sight is still unknown.
- A local HTTP failure does not automatically invalidate a valid copy obtained
  by another method; each attempt maintains its own diagnosis.
- The search scale for the insufficient number of useful candidates; a failure of
  removal of a URL is recovered first in the extraction layer.
- Implementation must be a configurable, unlogical execution engine
  specialized for assertions, domains or specific suppliers.

<a id="flujo-objetivo"></a>
## Target flow

1. Search Provider discovers candidates and returns typed content, metadata
   of origin and `provider_call_id`.
2. The planner selects a small and diverse range. Keep a reservation
   of candidates without making HTTP additional to the search engine.
3. `DocumentAcquisitionEngine` applies `ExtractionPolicy` to each candidate:
   full text included in Search, direct HTTP and, where there is an adapter,
   external extraction per URL. He records attempts and decisions.
4. A common `AcquiredDocument` delivers text to the existing chunker and ranking.
5. Citable texts have the origin and hash of document; the audit
   maintains IDs and hash of the content delivered to the validator.
6. Viewers show provenance, validity and recovery route. Evaluators
   calculate quality, cost, coverage and traceability by method.

<a id="contratos-propuestos"></a>
## Proposed contracts

`AcquiredDocument`: `requested_url`, `resolved_url`, `method`, `provider`,
`provider_call_ids`, `text`, `text_sha256`, `received_at`,
`source_fetched_at` (optional), `freshness_status`, `content_type`,
`attempts`, `status`, `failure`. The full text is not included in traces of
cost; is stored in a document store if it is implemented in full per URL.

`ExtractionPolicy`: `mode` (`DIRECT`, `PROVIDER`, `SMART`),
`min_document_chars`, `require_known_freshness`, `max_content_age_seconds`,
`allow_provider_extract`, `initial_batch_size`, time and cost limits.
The options are printed in the cache key. `DIRECT` retains the behavior
current; `SMART` uses full text from the supplier when the policy supports it.

The `evidence-search-response-v2` response is extended in an additive way. Each
evidence conserves legacy fields of HTTP and adds `document_provenance` and
`acquisition_attempts`. Each context conserves `source_id`, `context_id`,
`text_sha256`, `citation_eligible` and add reference to the document. The hash of
bundle v1 remains legible for historical replay; an v2 version will incorporate the
the source and hash of the document for further executions.

<a id="fases-y-criterios-de-aceptación"></a>
## Fases and acceptance criteria

<a id="fase-1-motor-y-procedencia"></a>
### Phase 1. Engine and provenance

- [x] Normalize full text against snippets / highlights in
      search adapters.
- [x] Generic engine with policy `DIRECT` / `PROVIDER` / `SMART`, classification of
      quality and validity, and diagnoses by attempt.
- [x] Use the same chunker / ranking / windows with any method.
- [x] Preserve the direct extraction as default mode and activate SMART
      by versioned configuration; initial planning does change
      to the progressive size set.
- [x] valid text tests, insufficient snippet, HTTP lock, validity
      unknown and traceability.

<a id="fase-2-planificación-y-recuperación"></a>
### Phase 2. Planning and recovery

- [x] Get candidates in progressive steps; stop when reaching the target
      citable without processing the entire first reserve.
- [x] Optional adapter to remove via URL with the supplier, subject to limits.
- [x] The Lite→Auto climbing responds to a lack of useful sources after exhausting
      obtaining candidates, not only to the HTTP's own failures.
- [x] Documentary cache per URL, content version and method; history
      direct HTTP negative separate from the supplier's results.
      Compatibility with the assertions cache.

<a id="fase-3-cadena-de-auditoría-y-observabilidad"></a>
### Phase 3. Audit chain and observability

- [x] Bundle hash v2, handoff and replay with provenance; reading v1.
- [x] `retrieval_summary` separates local HTTP, Search texts and URL extraction.
- [x] Estimated cost per call and cost observed per citable source, without
      confuse set rate with supplier's invoice.
- [x] Viewer web and Viewer diagnosis show method and validity; object
      public `evidence_used` carries the canonical provenance of the server.
- [x] Evaluators measure coverage, validity, citations, failures, latency and cost by
      method; contract and replay evidence.

<a id="fase-4-despliegue-y-comparación"></a>
### Phase 4. deployment and comparison

- [x] Shadow execution or configuration flag, not changed by surprise
      the evidence of production.
- [ ] Compare DIRECT and SMART on the same representative corpus: sources
      ciables and current, quality of verdict, valid quotes, latency and cost.
- [ ] Activate SMART only after reviewing results and operational documentation.

<a id="bitácora-de-avance"></a>
## Progress Log

<a id="2026-10-29--corrección-de-lectura-http-comprimida"></a>
### 2026-10-29 - Compressed HTTP reading correction

- The download rebuilds the response from bytes that HTTPX has already
  Uncompressed. Eliminates `Content-Encoding`, `Content-Length` and
  `Transfer-Encoding` from that copy to avoid a second decompression and
  `DecodingError` observed in order `98e5b32b-f47a-41ea-b27f-37277e0b0375`.
  The size limit continues to be measured on the uncompressed bytes.
- New tests cover gzip and deflate after redirection, and the rejection of
  the size of which is uncompressed above the limit. The
  5 directed streaming tests; the affected suite records past **177 and
  17 excluding ** by previous discards. `git diff --check`
  Come in. The campaign to measure the effect in verdicts is not deployed and repeated.

<a id="2026-10-29--protección-de-documentos-y-concurrencia-acotada"></a>
### 2026-10-29 - Protection of documents and restricted attendance

- The HTTP download reads on streaming and stops non-PDF responses by overcoming
  `EVIDENCE_MAX_DOCUMENT_BYTES` (4 MiB by default); PDF retains its limit
  15 MiB. Answers with excessive `Content-Length` are rejected before
  of reading the body. The `DOCUMENT_TOO_LARGE` rejection remains in the attempts and
  allows you to try another source. The HTTP double without streaming also preserve
  a control after discharge.
- `EVIDENCE_MAX_DOCUMENT_CHARS` (1 million by default) limits any text
  which enters the chunker, also from Search, URL extraction or
  I cache. Both limits are part of the response cache key.
- The chopping of extended phrases advances by index, without repeatedly copying the
  rest of the document; chunking and ranking pass to a thread auxiliary for not
  block probes or other server requests.
- The validator's Kafka consumer accepts `LIGHT_VALIDATION_MAX_IN_FLIGHT`;
  by default it remains in 1 and the overlay LOCAL configures 3. The tasks are expected
  during the closure. The previous behavior of self-commit of Kafka does not
  has changed; before using high concurrence with several consumers
  you must review the semantics of reattempts and delivery.
- The second attempt of Source Router's classifier only sends the domains
  still pending, retaining the route signature and the validation feedback.
- `/extraer` records reading / updating duration of quota, construction
  of request, structured call and parseus, in addition to use and repair, without
  record the user's text. It is observability: the model and the prompt
  remain the same until a quality / latency comparison is available.
- Evidence Search is declared with 2 replicas, resources and explicit probes in
  the base manifest. No E2E has been deployed or repeated; no
  There is still improvement of the latency measured.
- Verification: 174 affected tests pass and 17 previous tests of the
  disloading is excluded by the differences already documented;
  39 Router tests pass and 2 Router HTTP tests are excluded because
  are blocked in this environment (not counted as approved).
  The 20 JS tests of the Viewer, `git diff --check`, Python and YAML compilation
  of the modified manifests: correct.


<a id="2026-10-29--diagnóstico-de-la-campaña-direct-y-timeout-de-router"></a>
### 2026-10-29 - Diagnosis of the Router DIRECT and timeout campaign

- The `e2e-20261029-185623` campaign ended with 33 technical errors: the first
  order lost the TLS connection during the survey and the remaining 32 could not
  connect to Keycloak when the port-forward 7443 is gone. It did not produce a
  valid comparison with SMART.
- The worker LOCAL did receive orders, but `resolve_local_sources` was waiting alone.
  30 s. Source Router completed the search and classification of a route after
  of that period; the worker responded with `SOURCE_ROUTER` / `ReadTimeout` before
  invocar Evidence Search.
- The time frame is now configurable by `SOURCE_ROUTER_TIMEOUT_SECONDS` (180 s
  by default and in the ConfigMap). The orchestration test checks that the
  Configured value reaches HTTP: **30 request for the pass-** test.
- The cold capture had been applied only to the worker 1. To repeat the campaign,
  `EVALUATION_CAPTURE_COLD=true` must be in the three validation ConfigMaps
  and `EVALUATION_ALLOW_COLD=true` on Router and Evidence Search. The flags
  the time of this attempt were restored at the end; the
  image of the validator with the new timeout and keep an 7443 tunnel stable.

<a id="2026-10-28--subfase-2a-capacidad-de-extracción-por-url"></a>
### 2026-10-28 - Subphase 2A: URL extraction capacity

- `SearchProvider.extract(url)` is an optional capacity with a typed result;
  the engine invokes the adapter by `extract_with_provider`, without branches of
  specific business by supplier.
- Exa Contents requests full text and, if live reading is required,
  `maxAgeHours=0`. `statuses` is inspected per URL; a HTTP 200 response
  with failed state does not produce document. In strict politics only it is admitted
  `source=live`; an absent or cache provenance is not guaranteed for freshness.
- Tavily Extract requests text format and credit use; they are inspected
  `results` and `failed_results` per URL. The policy of live reading is
  states not supported before calling the API because endpoint does not provide
  the required guarantee.
- Contract tests for both adapters: **17 pasan** in
  `tests/api/test_common_search.py`, including crashes per URL with HTTP 200.
- The connection, budget and validation were completed in subphase 2B.

<a id="2026-10-28--subfase-2b-integración-y-diagnóstico-por-método"></a>
### 2026-10-28 - Subphase 2B: integration and diagnosis by method

- SMART test full text search, then direct HTTP and, only after failure
  direct, URL extraction if `EVIDENCE_ALLOW_PROVIDER_EXTRACT=true`.
  PROVIDER can use Search and URL extraction without trying your own HTTP.
  The ConfigMap conserves DIRECT and the new route is disabled.
- `EVIDENCE_MAX_PROVIDER_EXTRACT_CALLS=2` limits external calls from
  extraction on request, budget sharing between initial batch,
  reserve and climb. Before sending the URL to the supplier you require URL HTTP
  public by using the discharge validator.
- The external result goes through the same length controls, page of
  lock, chunker, ranking and citable context. The calls are long,
  ID, USD cost if the supplier informs you and I use if you inform you. The trace of
  Search is still separated from the extraction trail.
- The state of HTTP is kept directly even if the supplier recovers the text.
  The negative URL history uses only the direct HTTP result;
  an 403 is not erased by the successful supplier.
- `retrieval_summary` separates documents by method, extraction calls,
  informed cost, HTTP failures recovered and unknown validity. The new ones
  keys are in the response model to keep the contract strict.
- Search and Evidence Tests: **75 pass, 17 excluding** by
  pre-existing discharge errors described below. Two new tests
  cover recovery after 403, budget and unsafe URL.
- Next subphase: Versioned and metric documentary cache cost of
  Viewer / evaluators. A copy of a supplier with `UNKNOWN` validity never
  It'll turn `OBSERVED_NOW` to be cache.

<a id="2026-10-28--subfase-2c-instantáneas-y-reutilización-controlada"></a>
### 2026-10-28 - Subphase 2C: Instantaneous and controlled reuse

- Added `evidence_document_snapshots_v1`: each instant saves text
  full, standard URL, method, supplier, SHA-256 and date of receipt.
  Your ID depends on those values; a new version of the same URL conserves
  Another ID. TTL independent of the response cache: 7 days by default.
  Documents of more than 8 MiB are omitted to respect the limit of MongoDB.
- The reuse is disabled (`EVIDENCE_DOCUMENT_REUSE_MAX_AGE_SECONDS=0`).
  If a maximum positive age is set, the engine reads a snapshot
  full before repeating HTTP or URL extraction. A copy is marked
  `document_cache` and `CACHED_KNOWN_AGE`, with date of original reading;
  never labeled as current reading. Strict politics only accepts
  copies that initially had live observation and are still inside the
  time-frame set. The negative history is still separated by method.
- `document_provenance.snapshot_id` is linked to the hash bundle v2; the text
  You're in Mongo to audition the hash. A reading detects alteration of the
  content before reuse. If Mongo fails, the search continues
  normal routes of obtaining and failure is recorded.
- Instantaneous directed tests: **2 pasan**; search, Evidence Search,
  grounding and replay: **106 pass, 17 excluding** by the differences of the
  already registered download.
- Lasting limit: a snapshot of > 8 MiB keeps the hash in the response
  but not the full text; `snapshot_id=null` should be exposed and treated
  as non-audible by warehouse. The retention policy must be adjusted
  the actual duration of the assessment devices.

<a id="2026-10-28--subfase-3a-evaluación-y-costes-por-ruta"></a>
### 2026-10-28 - Subphase 3A: assessment and costs per route

- The Retrieval evaluator displays documents by method, copies with validity
  unknown, extracting calls and HTTP failures recovered by supplier.
  It maintains the existing lexical coverage, citation and latency metrics.
- The viewer's ledger generates a separate event by real call of
  `provider_extract`; does not charge back historical calls when the
  response comes from cache. `costDollars.total` of Exa is labeled
  `PROVIDER_ESTIMATE` because the contract itself describes it as estimated.
  Tavily's credits only become USD when the campaign declares
  `extract[].usd_per_credit`; otherwise, the cost is unknown. It also
  You can declare `usd_per_call`. The `search_cost_usd` addition sum search and
  external extraction, and the breakdown by component retains both routes.
- Cost and Viewer tests: **33 pasan**, with a pre-test excluded from the test
  wait for two validators when the fixture contains three. The new evidence
  cover Exa's estimate, Tavily's credits and cache reading.
- Pending: comparison DIRECT / SMART in representative corpus and decision of
  activation. The production policy has not been changed.

<a id="2026-10-28--subfase-4a-comparador-de-campañas"></a>
### 2026-10-28 - Subphase 4A: campaign comparator

- `evaluation.pipeline.compare_modes` accepts two campaigns saved and mixed
  execution by dataset, case, assertion text, validator, configuration and
  strategy. Rejects as `INCOMPLETE` a comparison with assertions
  different, uneven repetitions, response cache, different rates
  or undeclared modes. The Evidence Search response now includes
  `extraction_policy`, so the comparator demands DIRECT in the campaign
  base and SMART on the candidate.
- It presents by mode and difference SMART − DIRECT: citable sources, coverage of
  reference, correction of verdict, verified / rejected appointments, latency
  of Retrieval if it exists, HTTP, called Search / Extract, cost informed of
  extraction, unknown validity and recovered HTTP failures. Includes
  the year costs of the Viewer with its breakdown, without extrapolating the data that
  they do not exist in ancient artifacts.
- The Retrieval summary leaves the extraction cost in `null` if a
  no price information call; calculates cost informed per citable source only
  when all extraction calls have known cost. The ledger
  brand supplier errors as unknown billing, even if there is
  one rate per call.
- The web viewer explicitly shows `provider_extract` and `document_cache`,
  including the long-known copy mark. Don't confuse that copy.
  with a response observed at the present moment.
- Synthetic comparator test: **1 pass**. Two campaigns are still to be implemented
  real with the same corpus and service configurations DIRECT and SMART;
  The SMART flag continues to be deactivated in the ConfigMap.

Example of comparison, after two complete cold response campaigns:

```bash
PYTHONPATH=api:tests .venv/bin/python -m evaluation.pipeline.compare_modes \
  tests/data/evaluation/artifacts/<campana-direct> \
  tests/data/evaluation/artifacts/<campana-smart> \
  --output tests/data/evaluation/artifacts/evidence-mode-comparison.json
```

<a id="2026-10-28--intento-de-e2e-solicitado"></a>
### 2026-10-28 - Request for E2E

- `bash launch_e2e.sh` was executed after the implementation was completed
  local. It ended with 1 code: the
  `tests/data/evaluation/artifacts/e2e-20261028-201350` indica
  `COMPLETED_WITH_ERRORS`, 33 executions and 33 technical failures in
  `AUTHENTICATION` with `AUTHENTICATION_ERROR`. The report is in `report.md`.
- No execution reached Retrieval; this E2E does not verify the new engine.
  The script tests the services deployed, which must also incorporate
  these changes before the DIRECT / SMART comparison is representative.
  No quality results are recorded as a validation.
- Subsequent research with local calls: the real motif of the 33
  executions was `[Errno 1] Operation not permitted` when the socket opened
  from the sandbox; it was not a HTTP 401 or 403 response. Out of the sandbox,
  8074 and 8075 accepted TCP, but 7443 returned `Connection refused` because
  There was no active port- forward. A temporary tunnel `7443:443` was opened to
  Traefik: OIDC, gateway, Evidence Search and Source Router respondieron HTTP
  200 in your metadata / OpenAPI. The real `TokenProvider` got a token with
  validity of 300 s; a PET authenticated to a non-existing order passed the
  authentication and returned 404. The tunnel was closed later.
- To repeat the E2E you need the port-forward 7443 and run the
  calls off the sandbox with access to local network. Credentials
  existing ones worked on the localized test. After deploying the
  new code, run two cold campaigns and the comparator.

<a id="2026-10-28--verificación-local-final-de-esta-tanda"></a>
### 2026-10-28 - Final local verification of this band

- Python Suite affected: **165 pass, 18 excluding**. The exclusions are the
  17 pre-existing tests of the discharge and cost-legacy expectation
  detailed above; not presented as evidence.
- Viewer web: **20 pasan**. `node --check` in `app.js` and `i18n.js`, compilation
  Python of new and `git diff --check` modules: correct.
- The implementation of code and contracts is completed; the decision of the
  to activate SMART remains pending of the two comparable campaigns and of a
  E2E with operational authentication.

<a id="2026-10-28--inicio"></a>
### 2026-10-28 - Home

- `api/evidence-search/main.py`-reviewed, Exa / Tavily adapters,
  `api/common/utils/evidence.py`, bundle hash, web viewer and evaluators.
- Diagnosis: the search can already bring text, but `build_evidences_with_optional_contexts`
  always call `fetch_main_text` when you enable full text. The limit
  from supplier is 10 results; the internal budget can be 30.
- Additional diagnosis: with `max_results=10` and citable objective 1 can be
  schedule up to 8 candidates at the start. The cost metric of the Viewer now
  estimates calls from `provider_trace`, with configured rates.
- Next step: implement Phase 1 without yet changing active policy.

<a id="2026-10-28--primer-corte-funcional"></a>
### 2026-10-28 - First functional cut

- Added `app/acquisition.py`: generic policy `DIRECT` / `PROVIDER` / `SMART`,
  decision between full Search text and direct HTTP, diagnosis of attempts,
  document hash and status. `DIRECT` is left as default mode
  and in the ConfigMap; `SMART` is activated by `EVIDENCE_EXTRACTION_MODE`.
- Exa conserves `raw_content` even if it matches the excerpt. `content` and
  `highlights` alone is never considered a complete document.
- `build_evidences_with_optional_contexts` processes both methods with the same
  chunker, Ranker and windows; add `document_provenance`, context origin
  and hash of the document. `retrieval_summary` incorporates meters by method.
- The negative URL history does not interpret a copy of the supplier as
  direct HTTP access failure or success.
- Target tests: 4 pass (`smart_acquisition`, text equality Exa and
  direct context compatibility).
- When running the two full API suites: 63 pass and 17 fail in tests
  pre-existing discharge. The observed failures use double `Client.get`
  without the `follow_redirects=False` argument, or expect another URL validation.
  `document_fetcher.py` has not been modified; this divergence should be resolved
  separately before using the full suite as a deployment gate.
- Immediate pending: expand snippet and lock tests, adjust the
  progressive planning and propagating provenance to the public object of appointments.

<a id="2026-10-28--tanda-progresiva-y-handoff-de-procedencia"></a>
### 2026-10-28 - Progressive and handoff tow from origin

- `EVIDENCE_INITIAL_BATCH_SIZE=2` limits the first batch; the existing reserve
  continues to provide candidates until the target or budget is achieved.
  When text enrichment is deactivated, they continue to be delivered up to
  `max_results` URLs because there will be no replacement for cityability.
  It is included in the cache key to avoid reusing previous responses.
- The v1 bundle is maintained. An additional v2 hash links IDs, text delivered,
  background and metadata from the source. **The v2 hash links the
  document hash declaration, but does not replace the maintenance / verification of the
  original full text **, still pending in the documentary cache.
- The validator persists both handoff hashes. Evaluators check
  both when they exist and can read legacy artifacts with only v1. Play
  it rejects changes in origin even if the text does not change.
- `evidence_used` copies the canon provenance of the server. The web Viewer
  it has method and validity; the diagnostic viewer incorporates it in each
  context observed. Evaluation techniques include search documents,
  and rejected texts.
- Directed search / grounding / evaluation tests: 123 pass with 17 tests
  of the discharge device excluded by the previous divergence. Other suites of
  reporting / orchestration: 59 pass and fails a cost test that awaits two
  Validators when `order_costs` returns three; `viewer/costs.py` was not
  modified in this work. Syntax JS and `git diff --check`: correct.
- Next step: URL and documentary cache extraction adapters. The
  policy SMART is still deactivated in the ConfigMap (`DIRECT`).

<a id="2026-10-28--comprobación-y-punto-de-reanudación"></a>
### 2026-10-28 - Check and restart point

- The engine rejects an invalid URL and lock pages returned as
  `raw_content`, applying the same discard lock detector.
  New tests cover snippet without document, blocking, strict policy of
  freshness and direct 403. The sequence does not convert a copy of the validity
  unknown in citable when known freshness is required.
- Tests of the modified routes: 123 passed with 17 discharge tests
  excluded; `test_evidence_grounding`, `test_execution`, `test_viewer_build` and
  `test_viewer_contract` passed (54). `test_reporting` and orchestration of the
  Validator passed after simultaneously verifying the v1 and v2 hashes.
- `node --check` `app.js` and `i18n.js` and `git diff --check`: no errors.
- Other limits observed: an unmodified cost test fails to be expected
  two groups of validators where `order_costs` returns three. A test of
  Viewer HTTP server cannot open a local socket on this sandbox
  (`PermissionError`); your construction and contract tests do pass.
- The actual `node tests/frontend/unit/evidence-links.test.js` rendering test
  pass (19 tests), including new check of provenance and validity
  for an unused recovered evidence. His Harness was updated to load
  the new interface function.
- Final verification of affected Python suites, excluding 17 tests
  of the discard described above: **176 passage**. `git diff --check` and syntax
  of both JS files remain correct.
- SMART **mode should not yet be activated by defective**: no extraction
  managed by URL, documentary cache, real use measurement and comparison
  in representative corpus. ConfigMap conserves DIRECT.

<a id="continuación-concreta"></a>
#### Specific continuation

1. Read `git status --short` and this work log. Do not restore changes to others.
2. Run the affected Python suite, the 19 JS and `git diff --check` tests.
   Last run: 164 passed, 18 excluded (17 from the discharge and 1 cost
   legacy); then a summary expectation was corrected and passed its 2
   tests directed. Check the E2E if the services are accessible.
3. Save two cold campaigns of the same corpus and validator configuration,
   one with DIRECT and one with SMART and external extraction enabled. Compare
   with `evaluation.pipeline.compare_modes`; review quality, validity, latency
   and costs before you activate SMART by default.
4. Confirm the retention of snapshots against the retention of artifacts; when
   `snapshot_id=null` by document > 8 MiB, the full text is not left in Mongo.
   Check the real contract of Exa `statuses.source` in an environment with
   credentials: strict mode only supports `live` and closes to values
   Unknown.

Useful verification commands in this environment:

```bash
PYTHONPATH=api:tests .venv/bin/python -m pytest tests/api/test_common_search.py tests/api/test_evidence_search_units.py tests/api/test_evidence_grounding.py tests/evaluation/test_execution.py tests/evaluation/test_viewer_build.py tests/evaluation/test_viewer_contract.py -q -k 'not fetch_url_validation and not redirect_ and not html_article_body and not http_202_empty_body and not retry_after_pending and not rate_limited_response and not access_denied_is_not_retried and not retry_is_skipped and not pdf_content_is_extracted and not document_format_uses_payload and not pdf_extraction_is_offloaded and not plain_text_payload and not fetch_failure_exposes and not tls_hostname_mismatch and not connect_errors_do_not'
node --check web_classic/app/js/app.js
node --check web_classic/app/js/i18n.js
git diff --check
```

<a id="notas-de-reanudación"></a>
## Resumption notes

Before continuing, read this work log and `git status --short`. Do not rule out
changes of other authors. Run directed evidence search and
citation contract before extending the scope. Register here every change,
test and residual risk to allow the resumption of implementation later.
