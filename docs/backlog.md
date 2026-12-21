# Backlog posterior a v0.0.13d

Este registro conserva el alcance que figuraba como cierre integral de v0.0.13d y que no está implementado o aceptado. La implementación local de OAuth y cuotas pertenece al [alcance released](releases.md#v0013d--integraciones-oauth-y-cuotas-idempotentes), pero no satisface por sí sola estas puertas. Cada cierre exige evidencia del mismo SHA, configuración y entorno; la prioridad P0 se atiende de inmediato.

## Seguridad, admisión y operación

| Paquete | Trabajo pendiente | Puerta |
| --- | --- | --- |
| S04 | `NetworkPolicy` con `default-deny`, reglas mínimas y prueba de enforcement entre servicios sensibles. | Antes de acceso autónomo. |
| S05 | Aceptar cuotas de organización e integración bajo concurrencia, replay, fallos y límites de gasto; conciliar reservas y Kafka at-least-once, incluyendo ACK perdido, rebalanceo y efectos persistentes. | Antes de acceso autónomo. |
| S06 | Estado y vigencia de organización, usuario e integración; revocación efectiva y política de trabajos en curso. | Antes de acceso autónomo. |
| S07b | Identidad de productores y consumidores, ACL por topic/acción, política e idempotencia de eventos Kafka. | Antes de acceso autónomo. |
| S08 → S09 | Copia externa cifrada y restauración aislada de MongoDB y Keycloak; después migración soportada de MongoDB con retorno ensayado. | Restaurar antes de migrar o admitir datos a conservar. |
| S10 | Caché, rotación y fallo acotado de JWKS sobre la verificación criptográfica existente. | Antes de acceso autónomo. |
| S11/S12 | Aceptación integral de borde, aislamiento, gasto, baja, mensajería, recuperación y regresión LIGHT/SMART con SHA e imágenes efectivos en Hetzner. | Antes de apertura autónoma. |
| S03/OAuth | Completar pruebas negativas, replay/conflicto/cuota, aislamiento cruzado, rotación y suspensión en Hetzner; verificar retirada efectiva de `TrustNewsApi` y regresión de `TrustNewsWeb`. | Antes de declarar GO de integración. |

Las puertas S02/S03/S07a y S11-D/S12-D de demos guiadas mantienen su propio alcance en [v0.0.13b](releases/v0.0.13b.md); una campaña parcial no las cierra.

## Calidad y producto

- [ISSUE-017](issues.md#issue-017---representative-evaluation-of-factual-quality-and-adverse-content): homologar gold, ampliar corpus y repetir la aceptación factual.
- [ISSUE-021](issues.md#issue-021---a-recovered-source-can-self-confirm-the-news-and-circumvent-documentary-policy) y [ISSUE-026](issues.md#issue-026---recuperación-directa-de-fuentes-primarias-insuficiente): resolver adquisición de fuentes primarias y política documental con pruebas representativas.
- [ISSUE-025](issues.md#issue-025---timeout-de-evidence-search-deja-validadores-sin-decisión) y [ISSUE-027](issues.md#issue-027---una-orden-publicada-queda-sin-estado-terminal-por-timeout-de-sondeo): reproducir timeout y cierre terminal con tiempos y transiciones observables.
- Generación de aserciones en dos etapas: propuesta no implementada; evaluar calidad, latencia y coste antes de decidir su adopción.

El [rediseño frontend v0.0.14](next_releases.md#v0014--rediseño-frontend) incorpora ISSUE-009, ISSUE-010 e ISSUE-020. La beta autónoma pasa a v0.0.15; este backlog conserva sus bloqueos sin declarar una fecha de cierre no acreditada.
