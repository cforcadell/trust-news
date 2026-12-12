#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="infra"
DEPLOYMENT="keycloak"
CONTAINER="keycloak"
REALM="TrustNews"
CLIENT_ID="TrustNewsWeb"
GATEWAY_AUDIENCE="TrustNewsGateway"
GATEWAY_SCOPE_NAME="trustnews-gateway-audience"
KEYCLOAK_URL="${KEYCLOAK_URL:-https://assermetry.com/auth}"
FRONTEND_URL="${FRONTEND_URL:-https://assermetry.com/gui}"
WEB_ORIGIN="${WEB_ORIGIN:-https://assermetry.com}"

for command_name in kubectl python3; do
  command -v "$command_name" >/dev/null || {
    echo "ERROR: required command not found: $command_name" >&2
    exit 1
  }
done

observed_state="$({
  kubectl exec -i -n "$NAMESPACE" "deployment/$DEPLOYMENT" -c "$CONTAINER" -- \
    sh -s -- "$REALM" "$CLIENT_ID" "$GATEWAY_AUDIENCE" "$GATEWAY_SCOPE_NAME" "$KEYCLOAK_URL" "$FRONTEND_URL" "$WEB_ORIGIN" <<'KEYCLOAK_SCRIPT'
set -eu

realm="$1"
client_id="$2"
  gateway_audience="$3"
  gateway_scope_name="$4"
  keycloak_url="$5"
  frontend_url="$6"
  web_origin="$7"
kcadm=/opt/keycloak/bin/kcadm.sh
config="/tmp/kcadm-reconcile-web-$$.config"
trap 'rm -f "$config"' EXIT

test -x "$kcadm" || {
  echo "ERROR: kcadm is not available in the Keycloak container" >&2
  exit 1
}
: "${KEYCLOAK_ADMIN:?ERROR: KEYCLOAK_ADMIN is not configured}"
: "${KEYCLOAK_ADMIN_PASSWORD:?ERROR: KEYCLOAK_ADMIN_PASSWORD is not configured}"

"$kcadm" config credentials \
  --config "$config" \
  --server http://127.0.0.1:8080/auth \
  --realm master \
  --user "$KEYCLOAK_ADMIN" \
  --password "$KEYCLOAK_ADMIN_PASSWORD" \
  >/dev/null

client_rows="$("$kcadm" get clients \
  --config "$config" \
  -r "$realm" \
  -q "clientId=$client_id" \
  --fields id \
  --format csv \
  --noquotes)"
set -- $client_rows
if [ "$#" -ne 1 ]; then
  echo "ERROR: expected exactly one $client_id client in realm $realm; found $#" >&2
  exit 1
fi
client_uuid="$1"

backend_rows="$($kcadm get client-scopes \
  --config "$config" \
  -r "$realm" \
  --fields id,name \
  --format csv \
  --noquotes | grep -E ",${gateway_scope_name}$" | cut -d, -f1 || true)"
set -- $backend_rows
if [ "$#" -gt 1 ]; then
  echo "ERROR: expected at most one $gateway_scope_name client scope in realm $realm; found $#" >&2
  exit 1
fi
if [ "$#" -eq 0 ]; then
  scope_json=$(printf '{"name":"%s","protocol":"openid-connect"}' "$gateway_scope_name")
  "$kcadm" create client-scopes \
    --config "$config" \
    -r "$realm" \
    -f - <<<"$scope_json" \
    >/dev/null
  backend_rows="$($kcadm get client-scopes \
    --config "$config" \
    -r "$realm" \
    --fields id,name \
    --format csv \
    --noquotes | grep -E ",${gateway_scope_name}$" | cut -d, -f1 || true)"
  set -- $backend_rows
fi
if [ "$#" -ne 1 ]; then
  echo "ERROR: expected exactly one $gateway_scope_name client scope in realm $realm; found $#" >&2
  exit 1
fi
gateway_scope_uuid="$1"

mapper_rows="$($kcadm get "client-scopes/$gateway_scope_uuid/protocol-mappers/models" \
  --config "$config" \
  -r "$realm" \
  --fields id,name \
  --format csv \
  --noquotes | grep -E ",${gateway_scope_name}$" | cut -d, -f1 || true)"
set -- $mapper_rows
if [ "$#" -gt 1 ]; then
  echo "ERROR: expected at most one $gateway_scope_name audience mapper; found $#" >&2
  exit 1
fi
if [ "$#" -eq 0 ]; then
  mapper_json=$(printf '{"name":"%s","protocol":"openid-connect","protocolMapper":"oidc-audience-mapper","config":{"included.custom.audience":"%s","access.token.claim":"true","id.token.claim":"false"}}' \
    "$gateway_scope_name" "$gateway_audience")
  "$kcadm" create "client-scopes/$gateway_scope_uuid/protocol-mappers/models" \
    --config "$config" \
    -r "$realm" \
    -f - <<<"$mapper_json" \
    >/dev/null
fi

scope_state="$($kcadm get "client-scopes/$gateway_scope_uuid" \
  --config "$config" \
  -r "$realm" \
  --fields name,protocol \
  --format json)"
printf '%s\n' "$scope_state" | grep -F '"name"' | grep -F "\"$gateway_scope_name\"" >/dev/null || {
  echo "ERROR: client scope $gateway_scope_name has unexpected metadata" >&2
  exit 1
}
mapper_state="$($kcadm get "client-scopes/$gateway_scope_uuid/protocol-mappers/models" \
  --config "$config" \
  -r "$realm" \
  --format json)"
printf '%s\n' "$mapper_state" | grep -F '"included.custom.audience"' | grep -F "\"$gateway_audience\"" >/dev/null || {
  echo "ERROR: client scope $gateway_scope_name does not emit audience $gateway_audience" >&2
  exit 1
}

for presenting_client in "$client_id"; do
  presenting_rows="$($kcadm get clients \
    --config "$config" \
    -r "$realm" \
    -q "clientId=$presenting_client" \
    --fields id \
    --format csv \
    --noquotes)"
  set -- $presenting_rows
  if [ "$#" -ne 1 ]; then
    echo "ERROR: expected exactly one $presenting_client client in realm $realm; found $#" >&2
    exit 1
  fi
  presenting_uuid="$1"
  "$kcadm" update "clients/$presenting_uuid/default-client-scopes/$gateway_scope_uuid" \
    --config "$config" \
    -r "$realm" \
    >/dev/null 2>&1 || {
      default_scope_state="$($kcadm get "clients/$presenting_uuid/default-client-scopes" \
        --config "$config" \
        -r "$realm" \
        --format json)"
      printf '%s\n' "$default_scope_state" | grep -F '"name" : "'"$gateway_scope_name"'"' >/dev/null || {
        echo "ERROR: could not assign $gateway_scope_name to $presenting_client" >&2
        exit 1
      }
    }
done

"$kcadm" update "realms/$realm" \
  --config "$config" \
  -s "attributes.frontendUrl=$keycloak_url" \
  >/dev/null

"$kcadm" update "clients/$client_uuid" \
  --config "$config" \
  -r "$realm" \
  -s "rootUrl=$frontend_url" \
  -s "baseUrl=$frontend_url/" \
  -s "redirectUris=[\"$frontend_url/*\"]" \
  -s "webOrigins=[\"$web_origin\"]" \
  -s "attributes.\"post.logout.redirect.uris\"=\"$frontend_url/*\"" \
  >/dev/null

# kcadm returns an empty object when an object field is selected without its
# children. attributes(*) is required to verify the values inside the map.
printf '{"realm":'
"$kcadm" get "realms/$realm" \
  --config "$config" \
  --fields 'realm,attributes(*)'
printf ',"client":'
"$kcadm" get "clients/$client_uuid" \
  --config "$config" \
  -r "$realm" \
  --fields 'clientId,rootUrl,baseUrl,redirectUris,webOrigins,attributes(*)'
printf '}\n'
KEYCLOAK_SCRIPT
} 2> >(cat >&2))"

printf '%s\n' "$observed_state" | python3 -c '
import json
import sys

realm, client_id, keycloak_url, frontend_url, web_origin = sys.argv[1:]
try:
    state = json.load(sys.stdin)
except (json.JSONDecodeError, TypeError) as error:
    print(f"ERROR: kcadm returned invalid JSON: {error}", file=sys.stderr)
    raise SystemExit(1)

realm_state = state.get("realm") or {}
client_state = state.get("client") or {}
realm_attributes = realm_state.get("attributes") or {}
client_attributes = client_state.get("attributes") or {}

observed = {
    "realm": realm_state.get("realm"),
    "realmFrontendUrl": realm_attributes.get("frontendUrl"),
    "clientId": client_state.get("clientId"),
    "rootUrl": client_state.get("rootUrl"),
    "baseUrl": client_state.get("baseUrl"),
    "redirectUris": client_state.get("redirectUris"),
    "webOrigins": client_state.get("webOrigins"),
    "postLogoutRedirectUris": client_attributes.get("post.logout.redirect.uris"),
}
expected = {
    "realm": realm,
    "realmFrontendUrl": keycloak_url,
    "clientId": client_id,
    "rootUrl": frontend_url,
    "baseUrl": f"{frontend_url}/",
    "redirectUris": [f"{frontend_url}/*"],
    "webOrigins": [web_origin],
    "postLogoutRedirectUris": f"{frontend_url}/*",
}

if observed != expected:
    print("ERROR: Keycloak web alignment differs from the configured web contract", file=sys.stderr)
    print(f"expected={json.dumps(expected, sort_keys=True)}", file=sys.stderr)
    print(f"observed={json.dumps(observed, sort_keys=True)}", file=sys.stderr)
    raise SystemExit(1)

print(
    "keycloak_web_alignment=PASS "
    f"realm={realm} client={client_id} "
    f"keycloak_url={keycloak_url} frontend_url={frontend_url} web_origin={web_origin}"
)
' "$REALM" "$CLIENT_ID" "$KEYCLOAK_URL" "$FRONTEND_URL" "$WEB_ORIGIN"
