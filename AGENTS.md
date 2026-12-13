# Instrucciones de desarrollo de Assermetry

- Todos los desarrollos deben ser motores de ejecución reutilizables; nunca código para un solo caso concreto.
- No hacer commit ni push sin autorización expresa del propietario.
- Antes de diseñar o implementar, inspeccionar soluciones similares del repositorio y preservar sus contratos y patrones. Si un cambio transversal resulta mejor, aplicarlo coherentemente a las funcionalidades equivalentes.
- Evitar código espagueti y funciones o módulos duplicados. Adaptar una implementación existente antes de introducir otra.

## Frontend y perímetro

- La GUI estática permanece en `/gui/`, APIs públicas en `/backend` y Keycloak en `/auth` mediante el Gateway actual. No introducir namespaces, métodos HTTP ni vías de autenticación nuevos.
- Preservar OIDC `TrustNewsWeb`, refresh, logout, permisos del servidor, aislamiento de organizaciones, capacidades del backend y los modos LIGHT/BLOCKCHAIN.
- No guardar textos, evidencias ni tokens en almacenamiento persistente del navegador. Las preferencias de idioma, tema y menú pueden persistir; los borradores sólo en memoria y se eliminan al cerrar sesión.
- Las cuatro reglas BLOCK de Cloudflare proporcionadas por el propietario son invariantes obligatorios, incluida la independencia de BLOCK 1. Sus expresiones canónicas están en [docs/security/cloudflare-ux2-constraints.md](docs/security/cloudflare-ux2-constraints.md). Ningún frontend debe requerir cambiarlas.
- No incluir skills, tests, fixtures, credenciales, configuración privada ni archivos de desarrollo en el artefacto Nginx servido bajo `/gui/`.
- Consultar [.agents/skills/assermetry-frontend/SKILL.md](.agents/skills/assermetry-frontend/SKILL.md) para diseño, navegación, invariantes y pruebas.
