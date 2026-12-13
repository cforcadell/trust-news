---
name: assermetry-frontend
description: Mantener y evolucionar la GUI Vanilla JS de Assermetry preservando contratos, seguridad, semántica y perímetro Cloudflare.
---

# Assermetry frontend

Antes de cambios, leer `AGENTS.md`, inspeccionar una implementación equivalente en `web_classic/app/` y consultar las referencias de esta skill. La GUI usa HTML, CSS y Vanilla JS distribuidos bajo `/gui/`; sus APIs públicas están bajo `/backend` y Keycloak bajo `/auth`.

1. Inventariar la funcionalidad y el test actuales. Conservar selectores usados por los flujos existentes o actualizar ambos conjuntamente.
2. Reutilizar `fetchWithAuth`, renderizadores de datos y el sistema `I18N` existente. No duplicar funciones ni alterar semántica o scoring.
3. Mantener el estado sensible sólo en memoria. Comprobar permisos y capacidades a través de los contratos existentes; la UI no reemplaza la autorización de servidor.
4. Validar sintaxis, suites unitarias, rutas/métodos, distribución, tema/idiomas y vistas reales en navegador antes de proponer integración.
5. Registrar cada cambio y prueba en `working.md`; distinguir local, kind y perímetro real. No hacer commit, push ni despliegue sin autorización.

Referencias: [sistema visual](references/design-system.md), [navegación](references/navigation.md), [funciones](references/functional-invariants.md), [seguridad](references/security.md), [Cloudflare](references/cloudflare-constraints.md), [pruebas](references/testing.md).
