# Seguridad

Preservar Keycloak/OIDC `TrustNewsWeb`, refresh, logout, ocultación previa a la autenticación, aislamiento por organización, permisos de administración y `trust-read-all`, mTLS y autorización de servidor. No simular autenticación en producción. No guardar datos sensibles del flujo en `localStorage` o IndexedDB. Escapar texto dinámico y validar URLs externas; revisar `innerHTML`, atributos y eventos inline. No mostrar respuestas HTML del perímetro como datos del backend ni tratar todo 403 como expiración de sesión.
