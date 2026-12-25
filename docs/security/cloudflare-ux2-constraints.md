<a id="invariantes-cloudflare-para-la-gui-de-assermetry"></a>
# Cloudflare Invariants for the Assermetry GUI

Source: four expressions provided by the owner for the UX 2.0 order the 13-12-2026. They are the canonical reference of the project for this redesign. Its presence and validity in the actual perimeter must be verified separately; this file does not demonstrate the set-up.

The GUI is served under `/gui/`; the APIs under `/backend`; Keycloak under `/auth`. Do not create public routs or additional HTTP methods. Do not modify, deactivate or consolidate these rules during redesign. BLOCK 1 must remain independent even though BLOCK 2 currently covers your skates.

<a id="block-1--protección-mtls-de-administración-keycloak"></a>
## BLOCK 1 - mTLS administration protection Keycloak

```text
(http.host eq "assermetry.com" and
 (
  http.request.uri.path eq "/auth/admin" or
  starts_with(http.request.uri.path, "/auth/admin/") or
  http.request.uri.path eq "/auth/realms/master" or
  starts_with(http.request.uri.path, "/auth/realms/master/")
 ) and
 (not cf.tls_client_auth.cert_verified or
  cf.tls_client_auth.cert_revoked))
```

<a id="block-2--mtls-general-y-default-deny-de-namespaces-públicos"></a>
## BLOCK 2 - mTLS general and default deny of public namespaces

```text
(
  http.host eq "assermetry.com"
  and (
    not cf.tls_client_auth.cert_verified
    or cf.tls_client_auth.cert_revoked
    or not (
      starts_with(http.request.uri.path, "/gui/")
      or http.request.uri.path eq "/backend"
      or starts_with(http.request.uri.path, "/backend/")
      or http.request.uri.path eq "/auth"
      or starts_with(http.request.uri.path, "/auth/")
    )
  )
)
```

<a id="block-3--bloqueo-de-documentación-api-y-repositorios-git"></a>
## BLOCK 3 - API documentation blocking and Git repositories

```text
(http.host eq "assermetry.com" and
 (
  lower(http.request.uri.path) in {
   "/backend/docs"
   "/backend/docs/"
   "/backend/redoc"
   "/backend/redoc/"
   "/backend/openapi.json"
   "/.git"
   "/backend/.git"
  } or
  starts_with(lower(http.request.uri.path), "/.git/") or
  starts_with(lower(http.request.uri.path), "/backend/.git/")
 ))
```

<a id="block-4--restricción-de-métodos-http-del-backend"></a>
## BLOCK 4 - HTTP backend method restriction

```text
(http.host eq "assermetry.com" and
 (http.request.uri.path eq "/backend" or
  starts_with(http.request.uri.path, "/backend/")) and
 not (http.request.method in {"GET" "HEAD" "POST" "OPTIONS" "PUT"}))
```

<a id="comprobaciones-de-compatibilidad"></a>
## Compatibility checks

- HTML / CSS / JS / images / sources resources only under `/gui/` and distributed device without internal files.
- Login, callback and Keycloak loout only under `/auth` and `/gui/` according to current contracts.
- Public API calls to `/backend` only; methods limited to GET, HEAD, POST, OPTIONS and PUT.
- No front dependencies for `/backend/docs`, `/backend/redoc`, `/backend/openapi.json` or Git path.
- Local compatibility does not credit mTLS, revocation or actual response of Cloudflare. Test with approved test certificates before a GO of deployment.
