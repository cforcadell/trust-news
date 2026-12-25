<a id="assermetry--flujo-gitlab-github-y-release"></a>
# Assermetry - GitLab, GitHub and release

The development is integrated into `postTFM`, it is built and unfolds by the
GitLab manual pipeline and, after the candidate's acceptance, it is promoted to
`main` in GitHub and GitLab. Labelling and release pages are steps
later. Hetzner / K3s is preproduction, although the profiles end in
`-prod`. Publishing software does not authorize commercial access.

**The following writing, pipelines, merge, tag and deployment commands
are instructions for an expressly authorised subsequent execution.**
The v0.0.14 documentary closure does not run or prove their acceptance.

<a id="1-remotos-y-candidato"></a>
## 1. Remittances and candidate

The remote names used by the project are `origin` for GitHub and
`gitlab` for GitLab. `origin` can have several push URL; check them
locally before publishing and avoiding the dissemination of URL-included credentials.
The example of setting up a previous session does not test the current one.
Use `git push gitlab postTFM` for the explicit GitLab destination.

Local checks before the candidate is prepared:

```bash
git branch --show-current
git status --short
git rev-parse HEAD
git log --oneline v0.0.13d..HEAD
git diff --check
```

The reference sheet [v0.0.14](../releases/v0.0.14.md) analyzes the code of
`563f64fec4f4c1849c094dc3c697e2e42243fac8`. Your documentary changes not yet
They're in that SHA. After the authorized commission, identify the final candidate;
do not reuse the previous SHA as if it included those documents.

<a id="2-integración-y-publicación-del-candidato"></a>
## 2. Integration and publication of the candidate

Check the diff and select only the approved documents and files.
Keep the changes to others and do not use `git add .` as a review substitute.
If you need to incorporate `main`, solve and verify the resulting tree
before setting the candidate; a merger can change your scope.

Subsequent orders, subject to authorisation:

```bash
git checkout postTFM
git fetch origin main
git fetch gitlab main
# Integrar la base aprobada si procede y revisar sus conflictos y cambios.
git add <archivos-aprobados>
git diff --cached --check
git diff --cached --stat
git commit -m "docs: close v0.0.14 scope and prepare v0.0.15"
git rev-parse HEAD
git push gitlab postTFM
# Publicar también en GitHub usando el destino previamente comprobado.
git push origin postTFM
```

Save the final SHA and match it with both remote branches. A push doesn't prove
the execution and success of a pipeline.

<a id="3-preflight-build-y-despliegue-manual"></a>
## 3. Preflight, build and deployment manual

The effective configuration is in [`.gitlab-ci.yml`](../../.gitlab-ci.yml).
Admit `PIPELINE_ACTION=preflight`, `deploy` and `sync-scripts`; the latter
it publishes operational tools and does not replace an application deployment.
The workflow allows preflight for `infra-prod` and `apis-frontend-prod`.

| Step in GitLab, Run pipeline | Variables | Evidence |
| --- | --- | --- |
| Preflight infrastructure | Branch `postTFM`, `PIPELINE_ACTION=preflight`, `PROFILE=infra-prod`, `BLOCKCHAIN_ENABLED=OFF` | ID, SHA and access controls / TLS / Secrets applicable |
| Preflight application | Same SHA, `PIPELINE_ACTION=preflight`, `PROFILE=apis-frontend-prod`, `BLOCKCHAIN_ENABLED=OFF` | OFF / WARM code gate, render, access / Secrets / TLS and capture of reviews |
| Build and deploy | Same SHA, `PIPELINE_ACTION=deploy`, `PROFILE=apis-frontend-prod`, `BLOCKCHAIN_ENABLED=OFF` | `build.json`, images / digests, job build and job deploy manual, verification and rollback |

If the infrastructure also changes, use your dedicated profile and accept your
results before applying APIs. Do not combine profiles to hide the origin
from a failure. The `traefik-prod` and `blockchain-prod` profiles have windows
Your own. News Chain is managed by the engine in a blockchain mode; it is not
an independent value allowed by the current manual workflow.

Before you deploy, prepare image rollback / manifests / configuration and
reconcile S03 audiences declared for generation and validators with
News Handler on Hetzner, checking new tokens. The registered operating fix
Only in kind does not credit Hetzner. Do not include secrets or tokens in the notes.

CI requires CA and TLS name of K3s verified and `known_hosts` provided with
`StrictHostKeyChecking=yes`. Do not deactivate TLS validation. The prod checks
OFF / WARM; SQLite, PVC courier or courier's agents are not required
his old topology. FULL / COLD is not enabled to accept prod.

The build generates `build.json` and the job deploy uses:

```bash
skaffold deploy --build-artifacts=build.json --profile="$PROFILE"
```

This order is run by the pipeline with its ready access; it is not a shortcut
to omit their controls. With `apis-frontend-prod`, the pipeline applies the
Block chain mode using [the existing engine](../../scripts/k8s/set-blockchain-mode.sh).
OFF conserves Kafka and LIGHT and checks in-progress BLOCKCHAIN orders before
turn off the chain components. ON requires acceptance and gate of
security of its own. Keep the chain volumes for your history.

The Keycloak reconciliation and the MongoDB checks of the pipeline should not
be replaced by secrets within YAML or by unrecorded manual changes.
[Server Runbook](skaffold-server.md) · [Common procedures](k8s-common.md).

<a id="4-aceptación-del-candidato"></a>
## 4. Acceptance of the candidate

explicitly fix Kubernetes context of Hetzner and record SHA,
configuration and images / effective images without publishing identifiers
sensitive. Health consultations are complementary to the following:

```bash
kubectl --context <contexto-hetzner> get pods -n apis
kubectl --context <contexto-hetzner> get pods -n frontend
kubectl --context <contexto-hetzner> rollout status deployment/gateway -n apis
kubectl --context <contexto-hetzner> rollout status deployment/news-handler -n apis
kubectl --context <contexto-hetzner> rollout status deployment/frontend-web -n frontend
```

Functional acceptance is performed by the canon edge with authorized access,
Not just for a Service or a forward. Record the maintenance status
lock and store hostname, SNI and CA validation. As long as you follow the mTLS
the customer must have an approved certificate. Four.
[BLOCK rules](../security/cloudflare-ux2-constraints.md) son invariantes.

Check with approved budget and campaign separately:

- `/gui/`, resources and ES / IN; OIDC `TrustNewsWeb`, refresh and loget.
- Gateway rejects invalid absence / token and accepts correct permits;
  the isolation of organizations, roles and quotas according to the applicable scope.
- `/backend/docs`, Redoc and OpenAPI remain closed; conserved administration mTLS and authorization.
- LIGHT / SMART, generation / review, evidence, process, errors and added closure.
- v3 Consensus, administrative weights, freezing and historical orders v2.
- Only OFF / WARM in prod and SUMMARY / FULL / COLD rejection.
- BLOCKCHAIN only when ON and its specific tests are authorised.

Development, FULL retention and optional resilience extensions
Kafka does not become new prod blocks. The independent cats
[backlog](../backlog.md) admission is still in force. Register GO / NO-GO and
the limitations; the software sheet reference does not replace this evidence.

<a id="5-promoción-a-main"></a>
## 5. promotion a main

After accepting the candidate, open PR GitHub and MR GitLab from `postTFM`
a `main`, review content and checks and merge only with permission. No.
modify the accepted candidate or label additional changes without checking.

Check the references after the approved promotion:

```bash
git fetch origin main
git fetch gitlab main
release_sha=<sha-completo-del-candidato-aceptado>
git merge-base --is-ancestor "$release_sha" origin/main
git merge-base --is-ancestor "$release_sha" gitlab/main
git diff --exit-code "$release_sha" origin/main --
git diff --exit-code "$release_sha" gitlab/main --
```

If a merge changes the tree, set a new candidate and accept their changes
before you label. Merge commitments may differ between remote; tag
is fixed to the same accepted SHA, present in both stories, with a collared tree.

## 6. Release

Preconditions: exact candidate accepted in Hetzner, rollback prepared,
both `main` checked, diff reviewed without secrets and express authorization
for tag / push / publication. If `v0.0.14` already exists, stop and cross it; never
Move it or overwrite it to close a documentary discrepancy.

```bash
git tag --list v0.0.14
git ls-remote --tags origin refs/tags/v0.0.14 'refs/tags/v0.0.14^{}'
git ls-remote --tags gitlab refs/tags/v0.0.14 'refs/tags/v0.0.14^{}'
# Sólo si está ausente y todas las precondiciones están satisfechas:
git tag -a v0.0.14 "$release_sha" -m "Assermetry v0.0.14 — Evidence-based verification, UX and reliability"
git push origin refs/tags/v0.0.14
git push gitlab refs/tags/v0.0.14
```

Create the GitHub / GitLab release pages with the same
tag. Use [the closed sheet reference](../releases/v0.0.14.md) for scope and add
pipeline IDs, SHA, images and acceptance results really
obtained. Do not copy the pending boxes as they are exceeded or attribute the
kind tests to Hetzner environment.

The [catalogue](../releases.md) records the documentary closure of v0.0.14 with its
explicit limits; [version.md](../version.md) is reserved for v0.0.15 and
[working.md](../../working.md) keeps the follow-up active. Publish a
release does not remove mTLS or enable beta or commercial access automatically.
