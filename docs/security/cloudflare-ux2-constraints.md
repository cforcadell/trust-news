# Invariantes Cloudflare para la GUI de Assermetry

Fuente: cuatro expresiones proporcionadas por el propietario para el encargo UX 2.0 el 13-12-2026. Son la referencia canónica del proyecto para este rediseño. Su presencia y vigencia en el perímetro real deben verificarse aparte; este archivo no demuestra la configuración desplegada.

La GUI se sirve bajo `/gui/`; las APIs bajo `/backend`; Keycloak bajo `/auth`. No crear rutas públicas ni métodos HTTP adicionales. No modificar, desactivar ni consolidar estas reglas durante el rediseño. BLOCK 1 debe permanecer independiente aunque BLOCK 2 cubra actualmente sus paths.

## BLOCK 1 — Protección mTLS de administración Keycloak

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

## BLOCK 2 — mTLS general y default deny de namespaces públicos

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

## BLOCK 3 — Bloqueo de documentación API y repositorios Git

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

## BLOCK 4 — Restricción de métodos HTTP del backend

```text
(http.host eq "assermetry.com" and
 (http.request.uri.path eq "/backend" or
  starts_with(http.request.uri.path, "/backend/")) and
 not (http.request.method in {"GET" "HEAD" "POST" "OPTIONS" "PUT"}))
```

## Comprobaciones de compatibilidad

- Recursos HTML/CSS/JS/imágenes/fuentes sólo bajo `/gui/` y artefacto distribuido sin archivos internos.
- Login, callback y logout Keycloak sólo bajo `/auth` y `/gui/` según los contratos actuales.
- Llamadas API públicas sólo a `/backend`; métodos limitados a GET, HEAD, POST, OPTIONS y PUT.
- Sin dependencias del frontend respecto a `/backend/docs`, `/backend/redoc`, `/backend/openapi.json` o paths Git.
- La compatibilidad local no acredita mTLS, revocación ni respuesta real de Cloudflare. Probar con certificados de ensayo autorizados antes de un GO de despliegue.
