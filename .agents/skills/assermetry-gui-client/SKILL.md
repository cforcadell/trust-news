---
name: assermetry-gui-client
description: Analizar o probar los recorridos del cliente GUI de Assermetry y redactar prompts de aceptación de usuario, identidad OIDC, órdenes y permisos. Para cambios visuales o de código frontend, usar también assermetry-frontend.
---

# Cliente GUI

Lee `AGENTS.md` y `.agents/skills/assermetry-frontend/SKILL.md` antes de editar `web_classic/app/`. Esta skill se centra en el recorrido del usuario y la aceptación del cliente; la skill de frontend conserva los detalles de diseño, navegación, Cloudflare y distribución Nginx.

El cliente servido en `/gui/` usa Keycloak `/auth`, OIDC `TrustNewsWeb` y `fetchWithAuth` hacia `/backend` (`web_classic/app/js/app.js`). Revisa inicio, refresh, logout y limpieza de estado en memoria; editor/importación, generación y publicación; historial y detalle; validadores y administración. Las capacidades del backend gobiernan LIGHT/BLOCKCHAIN. `trust-read-all` controla la vista global de órdenes y `trust-admin` la administración; comprueba autorización también en servidor.

Al preparar una prueba o prompt GUI, cubre ES/EN, claro/oscuro, escritorio/móvil, teclado/foco, estados vacíos y de error, 403 del perímetro frente a 403 de permisos, órdenes pendientes y terminales, y cierre de sesión. No guardes texto, evidencias o tokens en almacenamiento persistente del navegador ni reintentes automáticamente una publicación incierta. Las cuatro reglas Cloudflare están en `docs/security/cloudflare-ux2-constraints.md`.

Usa `node --test tests/frontend/unit/*.test.js` para lógica local y `node tests/frontend/e2e/run-regression.js --validate` para configuración. La E2E real crea órdenes y requiere campaña autorizada. Distingue simulación Chrome, aceptación GUI con OIDC real y GO general de release; registra límites y resultados en `working.md` cuando el trabajo sea continuado.
