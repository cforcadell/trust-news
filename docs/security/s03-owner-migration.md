<a id="s03--migración-de-propietarios-legacy"></a>
# S03 - migration of legal owners

`scripts/security/migrate_s03_owners.py` generates membership associations for
exact legacy keys present in orders or quotas. Solve the `sub` of
human users enabled from the realm indicated by `KEYCLOAK_ISSUER_URL`
and only proposes configured keys like `<prefijo>_<sub>`. Calculates the `org_id`
deterministically from issuer and subject.

The engine is reusable in any accessible Kubernetes context. Always
receive `--context`; by default only consult. The application mode requires
repeat the context and SHA-256 of the revised plan. Before applying, go back to
read Keycloak and MongoDB and abort if the plan changed. Do not print `sub`, IDs of
owner or legacy keys. The review shows the user name and the
A number of counts per association.

The engine blocks the application if you find ambiguous keys, a key already
associated with another identity / organization or an inactive association. Non-reactive
suspended membranes, not reassign keys and not rewrite orders or quotas.
The update is idempotent: create the required indices and add aliases
without deleting existing ones. A subsequent execution must be reintroduced
inventory and review.

<a id="ejecución-operativa"></a>
## Operational implementation

1. Keep the maintenance lock active and verified during the window
   migration. Run from an authorized host with `kubectl` to destination,
   the checkout of the authorized version of the script and a Python environment with
   `httpx` and `pymongo`.
2. Compare the chosen context with the intended destination and generate the plan:

   ```bash
   CONTEXT=$(kubectl config current-context)
   "$HOME/trust-news-ops-venv/bin/python" scripts/security/migrate_s03_owners.py \
     --context "$CONTEXT"
   ```

3. Check `owner username`, `aliases`, `legacy_prefixes`, `orders`, `quotas`,
   unassigned key counts and `plan_sha256`. If there are conflicts, no
   to: to resolve them by a separate procedure with owner
   verified. No keys should be associated by approach or by name only.
4. Only with the exact context and plan revised, rerun with
   explicit application:

   ```bash
   "$HOME/trust-news-ops-venv/bin/python" scripts/security/migrate_s03_owners.py \
     --context "$CONTEXT" \
     --apply \
     --confirm-context "$CONTEXT" \
     --confirm-plan '<SHA256 revisado>'
   ```

   If the inventory changed, the engine rejects the hash and does not write.
5. Confirm `s03_owner_migration=APPLIED`, recount the membranes
   active without showing identifiers and testing the authenticated listing from the
   implementation. Maintaining the maintenance lock until the verification is completed
   of isolation and the rest of the window.

The conciliator does not open Cloudflare, does not modify Keycloak and does not deploy
services. The publication of the script to the operating host follows the flow
`sync-scripts`'s authorized; run the script from a local tree without
publish that SHA does not show that the operating host uses the same version.
