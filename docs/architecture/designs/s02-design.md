<a id="s02--diseño-del-motor-de-descarga-pública"></a>
# S02 - Public download engine design

**Status:**integrated implementation and local validation in kind completed; the operator confirms that the E2E authenticated LIGHT / SMART and DIRECT were completed correctly. The operator then confirms S02 also verified in Hetzner / K3s (2026-11-15); no execution detail or artifact was attached. The operational confirmation is separated from the local validation described here.**Scope:** SEC-02 and the SEC-19 safety test. The engine is shared between News Handler and Evidence Search; its limits and formats are validated configuration, not exceptions per URL or provide.

<a id="punto-de-partida"></a>
## Starting point

- `api/news-handler/main.py`: `_validate_import_url` resolves with `getaddrinfo`, but `requests.Session.get` reresolves. There are already blocks of non-public addresses, readdresses, retries, bytes and `trust_env=False`. Accepts non-standard ports and each timeout is applied by attempt.
- `api/evidence-search/app/document_fetcher.py`: `_validate_fetch_url` resolves before `httpx`; the transport can use another DNS response. There are already 80/443 ports, readdresses, streaming reading, byte limits and rebound budget. `AsyncClient` does not set `trust_env=False`; the use of environment proxies in this route should be removed.
- `tests/api/test_evidence_search_units.py`: a fixture `autouse` replaces `_validate_fetch_url` with a function that allows everything; the nominal validator test does not run the actual function. Some HTTP doubles also do not implement the actual signature.
- `api/evidence-search/app/acquisition.py`: validation before sending an URL to an external extractor is a prior check, does not control the connection that the provider makes. This contract is explicit in integration.

<a id="contrato-propuesto"></a>
## proposed contract

Create `api/common/utils/public_fetch.py` with an asynchronous API `fetch(url, policy, headers) -> FetchResponse` and a synchronous adapter for News Handler's endpoint `def`. `FetchPolicy` is immutable and valid when starting: schemes, ports, CIDR denied additional redirections, attempts, total and phase timeout, response bytes, allowed encoders and sizes after decompressing. The engine rejects authority or transport headers provided by the caller (`Host`, `Proxy-*`, `Connection`, `Transfer-Encoding`) and builds `Host` from the approved URL. `FetchResponse` retains final URL, state, necessary headers, curved body and structured diagnosis without sensitive data. The adapters keep their errors, `FetchResult`, HTML / PDF extraction, results classification and current HTTP contracts.

The engine serves **only to unreliable public URLs**. The calls to Admin, Keycloak, Kafka, IPFS, internal APIs and authenticated providers follow their own customers and contracts. No user request parameter can expand `FetchPolicy`.

<a id="decisión-de-destino-y-conexión"></a>
## Decision of destination and connection

1. Analyze the URL strictly: `http` / `https`, valid host DNS or IP, without user / password, empty host, significant fragment or ambiguous port. Standardize IDNA and port only once; reject ambiguous IP formats. The initial policy supports only 80 for HTTP and 443 for HTTPS. An additional port would require a decision to set up by profile and evidence of need.
2. Solve A and AAAA in the component that delivers the addresses to the connector. Reject whether the set is empty or contains any non-global, reserved, multitiast, loopback, local, private, or within CIDR-set-up. Literal IP is the same policy. A mixed DNS response is rejected completely.
3. Use a self-solving connector that gives the approved directions for that host and port to the **solo** socket; ban a second solution on the connection path. The implementation uses `aiohttp.TCPConnector` with controlled `resolver`, deactivated cache DNS and no reuse connections between jumps. The original URL is maintained as HTTP authority and TLS / SNI verification name; the IP only selects the socket. Check certificates with the usual CA and `check_hostname` warehouse; never degrade `verify=False`.
4. Disable environment and automatic configuration proxies (`trust_env=False` and without explicit proxy) in this route. If a proxy is needed in the future, its selection and output connections require a different contract that applies the policy at the output point; it is not enough to validate the destination locally.
5. Repeat decision and connection for each readdress, host variant and rery. Do not automatically follow redirections; solve relative `Location`, detect loops, reject HTTPS→HTTP and limit jumps. Each attempt gets a new DNS decision and is subject to the same policy.

The verifiable invariant is: **any connection opened by the engine has an approved IP / port destination in the same operation, and Host / SNI / TLS corresponds to the requested hostname**. It is not deducted from a prior validation call. A firewall or NetworkPolicy in S04 will add network defense, but does not replace this invariant.

<a id="presupuesto-y-errores"></a>
## Budget and errors

- A single monotonic gateway covers DNS, connection, TLS, readdresses, redeals, waiting and reading. Each phase timeout is hitched for the remaining time. The deadline is exhausted, and no other attempt is initiated.
- One limit per response is received bytes and another one is uncompressed; blocks are read and the connection is closed when you get over any. `Content-Length` allows early rejection, but does not replace the actual counter. The admissions must be decoded in streaming with limits; an unsupported coding fails in a closed way.
- Policy rejections (`UNSAFE_TARGET`, `UNSAFE_PORT`, `DNS_MIXED`, `PROXY_FORBIDDEN`, `TLS_INVALID`, `TOO_LARGE`, `TIME_BUDGET`) are stable results. IP, sensitive headers and URL with query are not recorded in ordinary logs. A policy rejection is not reprehensible; a transitional network failure can be retried if budget remains.
- The current values of News Handler (2 MiB, 3 readdresses, 2 retries; timeout configured to 20 s in Kubernetes) and Evidence Search (4 MiB general, 15 MiB PDF, 5 readdresses, 2 attempts, 15 rebound budget) are the basis for separate profiles. The new **total** budget is explicitly set up after measuring its impact; it is not inferred by adding existing timeouts.

<a id="secuencia-de-implementación"></a>
## Implementation sequence

1. **Local made:** common engine and profiles from configuration, `aiohttp` set on both images and build routs with `api/common`.
2. **Made locally:** News Handler uses the synchronous adapter and Evidence Search the asynchronous. The extraction and its external results are preserved. The external provider retains his semantics; his connection is outside the engine.
3. **Made locally:** in addition to IP, mixed DNS, DNS response change, redirection and decompression, there are controlled TLS / SNI and total Deadline tests. The TLS test generates a valid ephemeral certificate for the requested hostname and checks SNI and name verification; the total limit cancels a slow response without starting a late retreation.
4. **Kind validated:** Smoke of the News Handler import endpoint with public HTML, HTML / PDF direct extraction from the Evidence Search process and revision of an LIGHT order in `DIRECT` with new engine. The operator also confirms that the E2E authenticated LIGHT / SMART and DIRECT were completed correctly. The ConfigMap and the Deployments were left healthy in `DIRECT`. The E2E result is recorded as an operator confirmation, without an artifact or execution ID provided in this work log. No parameters were modified by an isolated sample. The validation of preproduction is pending before the overall acceptance of the package.

<a id="ganancia-costes-y-límites"></a>
## Profit, costs and limits

The main improvement is to close the window between validating DNS and connecting, maintaining a single contract for both services. The combined control of proxy, ports, readdresses and total budget is added, with comparable diagnoses.

The cost is another HTTP dependence on Evidence Search and a transport migration in both services. Resolve by attempt, do not reuse connections between jumps and verify each destination increases latency and DNS consultations. The blocking of mixed DNS responses, non-standard ports and unallowed encoders can reject previously accessible pages; regression must measure those cases before political adjustment. TLS verification can reveal sites with defective certificates that today only work by alternative routs. The engine does not control the traffic of the third party extractor or eliminate risks from HTML / PDF analysers; these limits are treated separately.
