<a id="validación-de-fases-s03-en-kind--05-12-2026"></a>
# S03 phase validation in kind - 05-12-2026

**Checkout:**`97e1816`, modified work tree.**Environment:**`kind-trust-news`.**Hetzner:** no campaign run. Private JSON, passwords and catches are not incorporated into Git. The following summary omits technical IDs and access data.

<a id="presupuesto-global-de-esta-refactorización"></a>
## Overall budget for this refactorization

The user authorized a **nuevo**budget of up to 15 real E2E requests for this entire cycle, separate from previous campaigns. In this validation**9/15**: zero was reserved in the campaign distributed without orders, zero in `all`, and nine in the actual campaign distributed. Six places remain unused. Each actual request sent or of uncertain result retains your reservation. The billing of LLM or search was not verified; the limit of applications is not a monetary limit.

<a id="resultados-reproducibles"></a>
## Reproductive results

| ID | Scenario and process | Private entry / output | Expected | Observed | Status | E2E |
| --- | --- | --- | --- | --- | --- | ---: |
| PHASE-01 | Separate PREPARE, `s03-refactor-zero-20261205` | `admin-state.json`, `manifest.json`, `accounts.json` | Three GUI, three OAuth, two organizations | High verified; kind `S03_INTEGRATIONS_ENABLED=true`, Blockchain OFF | PASS | 0 |
| PHASE-02 | Minimum copy to another directory and independent TEST | `manifest.json` + `accounts.json` → `test-results.json` | Run without Kubernetes context and without orders | 25 controls: 6 PASS, 12 SKIPPED, 7 BLOCKED; zero orders. He didn't pass `--context`. | PASS for separation; NO-GO for safety | 0 |
| PHASE-03 | CLEANUP separated and repeated | `admin-state.json` + `test-results.json` → `cleanup-results.json` | Delete and verify absence by ID | `CLEAN-EXACT PASS` twice; `clean` status | PASS | 0 |
| ALL-01 | `--phase all`, `s03-refactor-all0-20261205` | Same contracts in a directory | Run three phases and clean | PREPARE and CLEANUP PASS; TEST NO-GO by 0 budget and outstanding controls; 15 PASS, 15 SKIPPED, 4 BLOCKED | PASS for orchestration and cleaning | 0 |
| E2E-01 | PREPARE / TEST / CLEANUP separated, `s03-refactor-real-20261205` | Minimum copy to TEST and return of results | Six own orders and quota tests within nine shipments | 3 OAuth HTTP 202; 2 GUI with identified order; a GUI without ID after timeout; replay, conflict and exhaustion HTTP 401. TEST: 15 PASS, 27 FAIL, 4 BLOCKED | NO-GO | 9 |
| CLEAN-REAL | CLEANUP and the second implementation of the actual campaign | Additional inventory and results | Remove only identities and campaign orders | 3 users, 3 customers OAuth and 2 organizations present in the inventory; `CLEAN-EXACT PASS` in two executions; `clean` status | PASS | 0 |
| LIMIT-01 | `--max-e2e-tests 30` and `all` in Hetzner | CLI | Rejection before the cluster | Both commands ended with validation error | PASS | 0 |
| UNIT-01 | Budget, JSON contracts, GUI / OAuth provision and compilation | Tests locales | Existing limits, recovery and fogines | 19 PASS tests; `py_compile`, `bash -n` and `git diff --check` PASS | PASS | 0 |

**Used commands, without access data:** `python -m scripts.security.run_s03_campaign --phase prepare|test|cleanup|all --environment kind --campaign-id <id> --work-dir <privado> --max-e2e-tests 0|9`; TEST included `--ca-file` with the public certificate served by the local entrance. The entry to kind was opened outside the TEST process by a temporary forward port and closed at the end. The private routs were under `/tmp/s03-refactor-*/` and are not published as versioned artifacts.

<a id="incidencias-y-cobertura-pendiente"></a>
## Incidences and coverage pending

- The browser runner was able to authenticate GUI-A1 / A2 and create its orders, but its responsivity check failed. GUI-B1 ended up with a timeout without order ID. The GUI isolation controls received 401 instead of the expected refusal; they are not considered PASS.
- The three requests for compliance, conflict and exhaustion received 401. Each one consumed a square. They didn't get back on their feet.
- Rotation, suspension of JWT already issued and administrative verification of quotas remain `BLOCKED`: they require an administrative transition between public observations or an internal check in CLEANUP. No administrative access to TEST was transferred or marked as exceeding that coverage.
- This version does not yet demonstrate all the backups, digest / deployment preflashes, or the revocation of the Cloudflare certificate. Hetzner is still pending. The remains of Kafka, logs, backups or billing are governed by retention and were not erased from shared systems.
- The validation of TEST without `kubectl` was based on running the process without `--context` and on verifying that its modules do not matter administrative access. It is not possible to repeat with a system isolation that makes any access to Kubernetes impossible.

<a id="análisis-de-los-401-de-aislamiento-lectura-posterior-sin-nuevos-e2e"></a>
### Analysis of isolation 401 (later reading, without new E2E)

- The campaign kind previous `s03-kind-20261205g` got 403 for the GUI cross-reading with the same runner. In the new campaign, the three GUI sessions completed the login, but the 26 direct reading of detail / events returned 401He. `KeycloakVerifier` respond 401 before checking property when authentication fails; the property check responds 403. So, these 401 **do not demonstrate isolation** Not a data leak.
- The GUI-B1 writing case started at 20:18:22 UTC and ended at 21:18:00 UTC, although the browser error was a 30 timeout. The host's diary recorded `Clock change detected` to the 21:17:59 UTC. Between two events of the same start near the jump, 3.567,7 s of real watch and 14,1 s of monotonic watch were passed. The replays gave 401 to the 21:18:00 UTC and the GUI readings immediately after.
- The kind realm declares 300 s of life for access tokens and `TrustNewsWeb` has no override; each GUI reading session lasted 31–32. The normal expiry of these new tokens is not enough to explain the 401. One likely cause is the cache shared of internal tokens in `api/common/security/engine.py`: it retains a JWT up to a limit calculated with `time.monotonic()`, while the verifier uses the actual JWT expiry. If the host suspended or advanced the clock, Gateway could continue to send an expired internal token to the recipient, who would respond 401. The Gateway / News Handler looms from that window were not available to confirm the exact point of rejection.
- The browser runner consults foreign orders with `keycloak.token` directly, without calling `keycloak.updateToken(30)`, unlike GUI `fetchWithAuth`. It is appropriate to correct it and to verify first a HTTP 200 own reading in the same session: so a 401 cannot be confused with a denial of ownership. No additional E2E budget was repeated or used for this analysis.

**Close:**file exchange, persistent budget and deleted in kind have positive evidence. The E2E security and full coverage remain in**NO-GO**. Do not use the campaign on Hetzner until you solve the failures and recheck the pending scope without exceeding the global budget.
