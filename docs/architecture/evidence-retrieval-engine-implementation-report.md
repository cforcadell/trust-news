<a id="informe-de-implementación-del-motor-de-obtención-de-evidencias"></a>
# report of implementation of the evidence-gathering engine

**Date:**28 October 2026.**Scope:**local changes from Evidence Search, search adapters, citations chain, views and evaluation developed in this thread.**Status:**implementation and local tests completed; SMART activation and integral validation in outstanding deployment.**Note of validity:** this report retains the photo of the 28-10-2026. The
later configuration selects SMART for the current version; its status
environment acceptance is maintained in [the tab v0.0.14](../releases/v0.0.14.md). Do not use
Temporary statements of the report to infer effective configuration.

<a id="resumen-ejecutivo"></a>
## Executive summary

Evidence Search now has a configurable search engine that takes the URL discovered by a search provider and can get the document text by three ways: full text included in the search, direct HTTP and removal of a URL by the provider. The decision is expressed through policies `DIRECT`, `PROVIDER` and `SMART`. The ConfigMap retains `DIRECT` as an active policy and has the additional extraction by provider deactivated.

All the routes that produce a usable document are in the **same chunker, Ranker and Cipples** context builder. The source accompanies evidence to the validator, the audit of citations, the viewers and the evaluators. Change is a generic engine: it does not introduce special decisions by assertion, domain or site; the particularities of Exa and Tavily remain in its adapters.

The most important functional result is to be able to recover evidence when the direct download fails, for example in the face of an 403, without concealing that failure or presenting a copy of an unknown validity as a current reading. The real improvement of coverage, quality, latency and cost compared to `DIRECT` still requires two comparable E2E campaigns on the service deployed.

<a id="alcance-funcional-extremo-a-extremo"></a>
## extreme to extreme functional scope

```mermaid
flowchart LR
    A[Consultation and policy of sources] --> B[Search Provider: candidates and metadata]
    B --> C[Progressive planner]
    C --> D[Obtaining policy: DIRECT / PROVIDER / SMART]
    D --> E[Full text and source]
    E --> F[Quality and validity controls]
    F --> G[Chunker and common ranking]
    G --> H[Citable Contexts]
    H --> I[RAG validator and citations audit]
    I --> J[Public response and views]
    H --> K[Campaign evaluators and comparator]
    D --> L[Documentary and diagnostic snapshots]
    L --> J
    L --> K
```

| Etapa | Capacity implemented | Functional effect |
| --- | --- | --- |
| Discovery | Exa and Tavily normalize results and keep `raw_content` separate from `content`, snippets and highlights. | A search summary serves to select candidates, but is not cited as the full document. |
| Planning | First set-up, by default of two candidates; reserve of results already received; replacements and climbing of search when citable sources are missing. | It avoids processing all the results when the target is already covered and attempts to recover coverage before giving the search for failure. |
| Obtaining | Generic policy with Search text, download HTTP, optional documentary copy and URL removal of the provider. | You can choose the commitment between direct control, availability and dependence of the provider. |
| Validation of the document | Public HTTP URL for external extraction, minimum length, blocking page detection and policy of validity. | A HTTP 200 response or any text is not enough to produce a citable source. |
| Contextualization | Text admitted by any way enters the same partitioning, ranking and selection of windows. | Validators receive the same contract of contexts regardless of the method of obtaining. |
| citations and handoff | Contexts with ID, hash, eligibility and origin; hash of the v2 bundle with provenance; audit of the canon corpus. | A published citation can be linked to the context actually delivered and to the declared provenance. |
| Presentation and evaluation | Viewers show method and validity; metrics and ledger separate search, HTTP, extraction and cache. | You can inspect why a source was usable and measure the cost and effect of each route. |

<a id="semántica-de-las-políticas"></a>
### Policy semantics

| Policy | order for a URL | Uso previsto |
| --- | --- | --- |
| `DIRECT` | Documentary copy if your reuse is activated; otherwise, download HTTP itself. | Active behavior: direct reading of the URL, with diagnosis and retracts of the existing download. |
| `PROVIDER` | Full text included in Search; if external extraction is allowed, reusable documentary copy and then URL extraction. It does not open a new HTTP of its own to the source. | The area where it is preferred to delegate the acquisition to the provider, accepting its limits of coverage, cost and validity. |
| `SMART` | Full text of Search valid; then optional documentary copy; then own HTTP; if it fails, optional external extraction. | Hybrid policy that uses material already obtained, maintains a direct route and recovers failures with an external service. |

`PROVIDER` and `SMART` only accept `raw_content` as full Search text. If it is absent, it is too short, it looks like a blocking page or it is required to be known, it is rejected. Search text does not provide a verifiable tracking date here: it receives `freshness_status=UNKNOWN`. The date our service receives is not used as the date of capture of the source.

The accepted direct download is marked `OBSERVED_NOW`. The URL extraction only receives that mark when the adapter communicates a live reading. If known, Exa requests `maxAgeHours=0` and `source=live` for the specific URL; Tavily states that this guarantee is not supported in its extraction and strict policy does not accept the response. These rules express what the code is worth, not an independent test of the authenticity of the remote content.

<a id="por-qué-se-diseñó-así"></a>
### Why it was designed like this

Search and download are different operations. The search engine finds relevant URL, but its snippet can omit decisive data. Download directly allows you to apply our limits, inspect errors and know that we did a reading at that time; you can also fail for 403, CAPTCHA, traffic limits, difficult formats or network problems. To delegate the download can rescue those URL and take advantage of text that the provider already obtained, in exchange for additional cost, possible unknown antiquity and dependence on its API.

Hybrid policy keeps these differences visible. 403 direct followed by valid extraction produces usable evidence, **but the 403 is still registered** as a failure of HTTP The citable source is identified as `provider_extract`; the negative URL history continues to describe only the access HTTP The recovery does not fail the metrics or erase the original cause. The operational choice between `DIRECT` and `SMART` is reserved for comparable campaign data.

<a id="planificación-presupuestos-y-recuperación"></a>
## Planning, budgets and recovery

The planner diversifies the results and initially processes up to `EVIDENCE_INITIAL_BATCH_SIZE` candidates, respecting the objective of citable sources. If it does not reach this objective, it first consumes reserve candidates from the same response of the provider. Each URL is processed as a candidate once; replacing a failed URL with another is not a retraction of the first. Then you can run additional search rounds and, for Exa, move from Lite to Auto profile according to the utility of the results. The restrictions on the active strategy sources continue to be applied in the replenishment.

The external removal per URL is an optional `SearchProvider.extract` capacity, with a tipid result and a shared budget between initial, reserve and scalated tanda. The set value is `EVIDENCE_MAX_PROVIDER_EXTRACT_CALLS=2` on request. Before sending a URL to the provider it is valid that it is public HTTP by the download validator. The **outcome of that URL** is checked within the response: in Exa, `results` and `statuses`; in Tavily, `results` and `failed_results`. An HTTP 200 of the extraction endpoint does not amount to an acquired document.

The citable decision requires text accepted by the policy and at least a context produced by the ranking. If the obtaining fails or there are no appropriate contexts, the URL and its diagnosis can be left in the response, with `citation_status=unavailable`; no context is invented. `citation_eligible=true` means that the context passed these recovery controls. The semantic compatibility of the subpoena with the assertion remains the responsibility of the audit and the validator.

<a id="persistencia-vigencia-y-trazabilidad"></a>
## Persistence, validity and traceability

Each evidence incorporates `document_provenance`: method, provide when applying, requested and resolved URL, date of receipt, date of capture known when it exists, status of validity, SHA-256 of the text, request identifier of the provider and reference to instant. `acquisition_attempts` retains the sequence of decisions and attempts to extract, with duration, result and cost / use when the provider communicates it. Search's call track remains separate. `retrieval_summary` offers document meters by method, HTTP requests, external extractions, rejected text, unknown validity and recovered direct failures.

The `evidence_document_snapshots_v1` store keeps text snapshots per standard URL, method, provider and content hash. A new version of the text gets another identity. The set-up retention is seven days; the text above 8 MiB is omitted and in that case `snapshot_id` is empty. Mongo's failed writing or reading does not stop the normal obtaining. When reading a snapshot, you check your identity and hash before reusing it.

The reuse is **deactivated by defective** (`EVIDENCE_DOCUMENT_REUSE_MAX_AGE_SECONDS=0`). With a maximum positive age, the engine can read a copy before making HTTP or extracting per URL; the label is `document_cache` and the `CACHED_KNOWN_AGE`. The date of the original reading is retained. Strict policy only allows for the re-use of a copy originally observed live and within the fixed Deadline. The response cache by assertion remains different from this documentary warehouse; the extraction policy is involved in its key and the negative responses have TTL according to its transitional or permanent character.

There is a point limit in the current sequence: in `PROVIDER`, if the Search text is not used and `allow_provider_extract=false`, a failure is returned before a snapshot is consulted even if the document re-use is activated. It does not affect the current configuration, where the reuse and external extraction are disabled, but it is appropriate to remove this early return before combining `PROVIDER` with non-external reuse.

The evidence bundle v1 remains available for historical artifacts. `evidence_bundle_hash_v2` includes the canonical text of the contexts and the declared provenance, including hash of the document, snapshot ID and supplier identifiers. The validator keeps both hashes in the handoff and the replay / evaluator checks v2 when he's present. `evidence_used` is built from the recovered canon contexts, not from links invented by the model, and transmits its provenance. This encapsulation detects alterations of the material delivered or its declaration of origin; **does not in itself demonstrate that the original site published that text**The subsequent audit of the full document depends on the existence of a retained snapshot.

<a id="viewers-evaluación-y-coste"></a>
## Viewers, evaluation and cost

The web viewer presents the method of obtaining and the validity of the evidence: text extracted by providing, direct reading or documentary copy, with unknown states, now observed and a copy of known antiquity. The diagnostic viewer retains the provenance along with the contexts and the state of citations. The contracts are additives, so that earlier artifacts without these fields remain legible.

The Retrieval evaluator exposes documents by method, citable sources, reference coverage, HTTP attempts, extractions by provider, recovered failures and unknown validity. Existing metrics of citations, ranking, verdict and latency are still available. The cost ledger records an event per real extraction call and separates that component from Search. A response served from cache does not again load historical calls. Exa `costDollars.total` is labeled as a provider's estimate; Tavily's credits are converted to USD only if the campaign declares a credit fee, or an explicit call rate is used. When a price is missing or a call fails without billing information, the cost remains unknown; it does not become silently zero.

`evaluation.pipeline.compare_modes` compares two campaigns saved `DIRECT` and `SMART`. Set dataset, case, text of assertion, ID and validator version, strategy and number of repetitions. Mark `INCOMPLETE` if different groups, there are response cache hits, different rates or undeclared modes. For comparable campaigns, it calculates differences in citable sources, coverage, verdict correction, citations, latency, called HTTP / Search / Extract, informed cost, validity and recoveries, and includes the total of the viewer. The comparator is tested with synthetic data; **there is still no real comparison DIRECT against SMART** in the artifacts of this thread.

<a id="configuración-activa-y-límites-operativos"></a>
## Active configuration and operating limits

| ConfigMap Configuration | Value | Current consequence |
| --- | --- | --- |
| `EVIDENCE_FETCH_FULL_TEXT` | `true` | It is an attempt to obtain text and build ciable contexts. |
| `EVIDENCE_EXTRACTION_MODE` | `DIRECT` | The hybrid route is implemented, but is not used in the configured deployment. |
| `EVIDENCE_ALLOW_PROVIDER_EXTRACT` | `false` | No additional URL extraction calls are made. |
| `EVIDENCE_MAX_PROVIDER_EXTRACT_CALLS` | `2` | Limit prepared for when that capacity is enabled. |
| `EVIDENCE_REQUIRE_KNOWN_FRESHNESS` | `false` | The policy can admit copies of unknown validity when you activate `SMART` or `PROVIDER`. |
| `EVIDENCE_DOCUMENT_REUSE_MAX_AGE_SECONDS` | `0` | They are kept instantaneous, but are not reused for new requests. |
| `EVIDENCE_DOCUMENT_SNAPSHOT_TTL_SECONDS` | `604800` | Seven days of the stored text. |
| `EVIDENCE_INITIAL_BATCH_SIZE` | `2` | The progressive planning does change the initial tanda also in `DIRECT`. |

The provider profiles and the amount of results remain configurable. Add another provider requires an adapter that normalizes the results and, if it offers URL extraction, implement the optional `extract` capacity; the engine does not need business rules for that provider.

<a id="escenarios-funcionales-verificables"></a>
## Vergible functional scenarios

| Status | Expected outcome |
| --- | --- |
| Search returns valid full document in `SMART` | `provider_search_text` is used, it is labelled as unknown and passed to the common pipeline without direct HTTP. |
| Search returns only snippet or highlight | It is discarded as a document; the following permitted route is tried. |
| The source blocks the HTTP itself and the external extractor gets valid text | The direct failure is kept, the `provider_extract` copy is quoted and a recovery is recorded. |
| The external endpoint responds 200, but the specific URL fails | The extraction is failed; no citable context is created. |
| Known validity required and Search provides no verifiable date copy | The copy is rejected; a route capable of crediting current reading is tested. |
| There is a reusable snapshot within the set age | `document_cache` is used with original date and hash verified; no other extraction is charged. |
| No route delivers text or ranking does not create contexts | The source is still diagnosed, but not ctable. |

<a id="verificación-realizada-y-alcance-de-sus-conclusiones"></a>
## Verification and scope of its findings

- In the last local band registered at the [work log implementation](designs/evidence-retrieval-engine-plan.md) passed **165 Python tests**of the affected areas;**18 were excluded**. Seventeen correspond to pre-existing differences between test doubles and the URL download / validator; one to a prior cost expectation that counts two validators although the fixture contains three. Exclusions do not amount to overruns.
- **20 tests were passed on to the web** Viewer. They also passed the syntax check of the two edited JS modules, the Python compilation of the new modules and `git diff --check`. These checks are based on local contracts and scenarios; they do not measure actual quality of evidence in production.
- The E2E attempt saved in [the campaign report](../../tests/data/evaluation/artifacts/e2e-20261028-201350/report.md) ended with 33 technical failures in `AUTHENTICATION`, all before Retrieval. The cause observed was `Operation not permitted` when it opened sockets from the sandbox, not an 401/403 rejection of credentials. In tests located outside that limit, OIDC and the services responded, the tokens provider obtained a token and an authenticated call came to the application. The local 7443 tunnel needed for that tour is already closed. This E2E **does not value the new** engine and the services deployed must first incorporate the local code in order to measure it.

<a id="pendiente-para-cerrar-el-alcance-funcional-en-despliegue"></a>
## pending work to close the functional scope in deployment

1. Unfold the code and run a complete E2E campaign with the active OIDC port-forward and access to the local network. Confirm that each execution reaches Retrieval and that the viewers show provenance and validity.
2. Run cold campaigns `DIRECT` and `SMART` with the same corpus, validator, strategy and rates. Enable external extraction in the SMART campaign and use the comparator; review cible sources, references, verdicts, citations, latency, cost and freshness before changing the active value of the ConfigMap.
3. Adjust the retention of snapshots to the desired life of the evaluation devices. For documents above 8 MiB, define whether the hash without full text is enough.
4. Check in a real execution the contract of validity of the Exa extraction (`statuses.source`) and keep the policy strictly closed to unrecognized values.

<a id="mapa-de-la-implementación"></a>
## Map of implementation

| Module | Main responsibility |
| --- | --- |
| [`api/evidence-search/app/acquisition.py`](../../api/evidence-search/app/acquisition.py) | Policy, routing order, text and validity controls, attempt diagnoses. |
| [`api/evidence-search/app/document_store.py`](../../api/evidence-search/app/document_store.py) | Identity, persistence and verified reuse of instantaneous. |
| [`api/evidence-search/main.py`](../../api/evidence-search/main.py) | Planning, budgets, integration with contexts, response, caches and summary of Retrieval. |
| [`api/common/search/`](../../api/common/search/) | optional extraction contract and Exa / Tavily adapters. |
| [`api/common/utils/evidence_bundle.py`](../../api/common/utils/evidence_bundle.py) and [`api/common/utils/evidence.py`](../../api/common/utils/evidence.py) | Hashes of handoff and citations built from recovered contexts. |
| [`api/validate-asertions/main.py`](../../api/validate-asertions/main.py) | Delivery of the corpus to the validator and audit of the declared citations. |
| [`web_classic/app/js/app.js`](../../web_classic/app/js/app.js) | Presentation of method and validity on the web view. |
| [`tests/evaluation/pipeline/metrics.py`](../../tests/evaluation/pipeline/metrics.py), [`tests/evaluation/viewer/costs.py`](../../tests/evaluation/viewer/costs.py) and [`tests/evaluation/pipeline/compare_modes.py`](../../tests/evaluation/pipeline/compare_modes.py) | Metric, cost and campaign comparison. |
| [`k8s/apis/evidence-search/base/configmap.yaml`](../../k8s/apis/evidence-search/base/configmap.yaml) | Values prepared to deploy and activate policies. |

The [API documentation](apis/evidence-search.md) describes the Evidence Search contract; the [work log](designs/evidence-retrieval-engine-plan.md) retains the subphases, tests and restart points.
