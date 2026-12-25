<a id="campaña-s03-en-fases-separadas"></a>
# S03 campaign in separate phases

The same executor is used in `kind` and Hetzner: `prepare`, external deployment ON, `verify-on`, `test`, `cleanup`, external deployment OFF and `verify-off`. `prepare`, `verify-on`, `cleanup` and `verify-off` are run in the host with Kubernetes context. `test` is run in a VM without kubeconfig, MongoDB access or Keycloak Admin. There is no `all` phase. The engine does not launch pipelines or apply configuration changes to enable OAuth.

<a id="presupuesto-y-ficheros"></a>
## Budget and files

`--max-e2e-tests` supports 0–15 per campaign. Each request that could create a order reserves a place before being sent; timeout and uncertain result keep the reservation. The campaign limit does not extend the approved aggregate budget. `--resume` keeps the budget and does not repeat an uncertain writing.

TEST supports `--evaluation-level` repeated to compare LIGHT orders with the same text through the first OAuth integration. Example: `--evaluation-level OFF --evaluation-level SUMMARY --evaluation-level FULL`. Each level reserves a square and consumes a coupon unit; the IDs of additional orders are recorded for cleaning and the administrative snapshot counts all orders by identity. Configure the quota of such integration and the organizational quota to cover the number of levels. `OFF` omits the optional field of evaluation and uses the default of the Gateway. `FULL` needs persistent, scribable and shared `EVALUATION_ARTIFACT_ROOT` by News Handler, Source Router, Evidence Search and validators.

The `SUMMARY` / `FULL` capture also requires server authorization: a disposable integration must be included by the exact ID in News Handler's `EVALUATION_ALLOWED_INTEGRATIONS`. This exception is maintained only during the test and is withdrawn when the identity is cleaned; a high role is not added or all customers are authorized.

The private directories are `0700` and the `0600` files. The administrative host retains `admin-state.json`, `deployment-on.json`, `deployment-off.json`, `cleanup-results.json` and `final-report.json`. TEST is only transferred `manifest.json` and `accounts.json`; TEST returns `test-results.json` and, during life cycle transitions, `admin-request.json`. The host returns `admin-response.json` to TEST. `e2e-budget.json` and `lifecycle-private.json` remain in TEST; the latter contains a temporary JWT and is never transferred. No JSON campaign gets on Git. The Cloudflare client certificate and its key are only in the TEST VM.

PREPARE reads `--campaign-spec-file`, a JSON profile versioned with organizations, identities, quotas and actions. The [profile mixto](s03-campaign-example.json) reproduces the A / B campaign and the [profile solo OAuth](s03-campaign-oauth-only.json) allows you to test integrations without recreating GUI accounts. Both are synchronized with the operating scripts. The engine validates the references, IDs, limits, permitted actions and presence of at least one OAuth integration before creating resources. The profile is copied in the administrative journal to keep the exact inventory. It contains no secrets. To maintain the cases of quota of these profiles, the first integration has 1 limit; changing the quotas requires a review of the expectations of the TEST.

PREPARE and CLEANUP use administrative connections to MongoDB and Keycloak using `kubectl port-forward`; they do not need the public mTLS client certificate. Only TEST receives `--cert-file` and `--key-file` from the external VM.

<a id="contrato-de-evidencia-de-despliegue"></a>
## evidence of deployment contract

Each verification receives a private JSON `0600` with the same scheme in both environments:

```json
{
  "schema": 1,
  "environment": "kind",
  "candidate_sha": "<SHA completo de 40 o 64 hexadecimales>",
  "deployment_id": "<identificador del despliegue externo>",
  "images": {
    "gateway": "sha256:<64 hexadecimales>",
    "admin": "sha256:<64 hexadecimales>",
    "news-handler": "sha256:<64 hexadecimales>",
    "generate-asertions": "sha256:<64 hexadecimales>"
  }
}
```

In Hetzner, the operator obtains the SHA, identifier and didests of the approved candidate's pipeline and `build.json`; in kind, the local plutonium versioned. The engine is able to match the four diplants with the `imageID` of all Ready pops, the effective variables of OAuth and Blockchain of the applicable containers and the ConfigMaps. The SHA is a statement of the external artifact: it must also be checked with the provenance of the local pipeline or build before delivering the JSON. Do not include tokens or keys.

<a id="secuencia-común"></a>
## Common sequence

Replace `<ENTORNO>` with `kind` or `hetzner`, `<CONTEXTO>` with the corresponding administrative context and `<TRABAJO>` with a new private directory. PREPARE accepts the existing effective OAuth value (ON or OFF) and saves it in `admin-state.json`; it does not change the configuration. Blockchain must remain OFF. `VERIFY ON` requires OAuth to be effectively ON before TEST. In kind, PREPARE supports local URLs HTTP (S); for a TEST VM in another host, the routs must be achievable from that VM.

```bash
ADMIN=(--environment '<ENTORNO>' --context '<CONTEXTO>' \
  --campaign-id '<ID_CAMPAÑA>' --work-dir '<TRABAJO>' --max-e2e-tests 0 \
  --campaign-spec-file docs/security/s03-campaign-example.json)
# En kind añadir --frontend-url y --gateway-url correspondientes al Ingress.
python -m scripts.security.run_s03_campaign --phase prepare "${ADMIN[@]}"
# Revisar el plan y la capacidad de borrado antes de aplicar:
python -m scripts.security.run_s03_campaign --phase prepare "${ADMIN[@]}" --apply
```

PREPARE ends with `WAITING_FOR_DEPLOYMENT`. If you partially fail, keep `admin-state.json` and run CLEANUP; do not repeat high. After running **off the** engine, the ON: GitLab version deployment in Hetzner or the local kind procedure. Check your login and provenance, prepare `deployment-on.json` and run:

```bash
python -m scripts.security.run_s03_campaign --phase verify-on "${ADMIN[@]}" \
  --deployment-evidence-file '<TRABAJO>/deployment-on.json'
```

Only `VERIFY_ON PASS` allows to copy `manifest.json` and `accounts.json` to the TEST VM. Use the authorized channel, without copying `admin-state.json` or the JSON of deployment. In Hetzner the documented channel is SCP by the 2222 port. TEST requires the same versioned executor file as PREPARE; the manifesto links your hash and disposable credentials.

For each accepted order with HTTP 202, TEST is able to check your detail during a bounded deadline and requires at least one assertion. A final failure state, an inaccessible detail or the maturity of the Deadline stop new high and leave `NO-GO`; the already recorded reserves are not released. The HTTP 202 is a proof of receipt of the application, not of the generation or validation.

```bash
python -m scripts.security.run_s03_campaign --environment '<ENTORNO>' \
  --phase test --campaign-id '<ID_CAMPAÑA>' --work-dir '<TRABAJO_TEST>' \
  --max-e2e-tests 0
```

In Hetzner add `--cert-file` and `--key-file` by pointing to the private files of the mTLS client certificate in the VM TEST; TLS is valid with the indicated CA or system storage. In kind, TEST allows TLS to be signed only in that environment and can use the local Ingress. TEST does not receive `--context`. If interrupted, use `--resume` with the same files and budget; do not send a ambiguous creation.

TEST ends first with `TEST_RESULT WAITING_ADMIN` and writes `admin-request.json`. Copy that file and the current version of `test-results.json` to the administrative host. Review the action and run on that host:

```bash
python -m scripts.security.run_s03_campaign --phase admin-action "${ADMIN[@]}" --apply
```

The engine uses the plan / hash of the packer S03 for the disposable integration identified in the request, records the action before applying it and writes `admin-response.json` copy that response to the TEST VM and repeat the TEST command with `--resume`. The same exchange is repeated for `rotate`, `suspend` and `reactivate`; TEST validates the old credential, the JWT issued before suspension and new credential. JWT continue to be in force, complete the suspension transition promptly. `started` no result `applied`, do not automatically repeat it: inspect Keycloak and the private newspaper. If TEST ends with `NO-GO`, continue with CLEANUP. `admin-response.json` The rotation contains only the new disposable credential and should be kept in the private channel, not included in reports.

Return `test-results.json` to the administrative host and run CLEANUP even if TEST failed or did not start:

```bash
python -m scripts.security.run_s03_campaign --phase cleanup "${ADMIN[@]}" --apply
```

If CLEANUP fails, contain access with the OFF candidate and resume the deletion from the private newspaper when the case is resolved. After the OFF external deployment, create `deployment-off.json` with the same structure and run:

```bash
python -m scripts.security.run_s03_campaign --phase verify-off "${ADMIN[@]}" \
  --deployment-evidence-file '<TRABAJO>/deployment-off.json'
```

`verify-off` can record the containment even if the deletion remains pending; the final report is only issued after verified CLEANUP and OFF. The revocation of the Cloudflare test certificate and the public verification of its rejection are the operator's: the engine does not administer Cloudflare. Remains in Kafka, logs, backups or billing are recorded according to your retention policy.

<a id="límites-de-la-aceptación"></a>
## Limits of acceptance

The `outcome=PASS` field of the final report is limited to the automated phases. `security_decision` remains `PENDING_EXTERNAL_GATES` until all components, backups, TLS, Cloudflare and certificate revocation are accepted; any automated failure produces `NO-GO`. `verify-on` and `verify-off` check four critical loads. Do not run real traffic on Hetzner until you validate this exchange distributed in kind, review candidates ON / OFF and credit the deployment preflyts.
