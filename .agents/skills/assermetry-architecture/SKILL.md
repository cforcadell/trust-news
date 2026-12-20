---
name: assermetry-architecture
description: Analizar o diseñar cambios transversales de Assermetry entre servicios, datos, seguridad, modos LIGHT/BLOCKCHAIN y despliegue. Usar también para redactar prompts de arquitectura basados en el repositorio.
---

# Arquitectura de Assermetry

Trabaja desde el checkout actual. Lee `AGENTS.md` y comprueba rama, cambios pendientes y documentos vigentes antes de atribuir un comportamiento al sistema. `docs/README.md` orienta la documentación; `docs/architecture/TrustNews_detailed.md` y `docs/architecture/designs/` son contexto de diseño, pero el código y los manifiestos deciden qué está implementado. No conviertas una propuesta histórica en una capacidad activa.

## Recorrido

1. Dibuja el camino afectado desde `api/gateway/main.py` hasta `api/news-handler/main.py`, los contratos de `api/common/models/`, Kafka, workers y, cuando corresponda, Source Router, Evidence Search, IPFS y `news-chain`. Usa `docs/architecture/kafka-messaging-and-use-cases.md` como índice y verifica sus afirmaciones contra el código.
2. Identifica el propietario de cada dato y transición: identidad/autorización en Gateway y `api/common/security/`, orden y cierre en News Handler, contratos en `api/common/models/`, consenso en `api/common/utils/scoring.py`, despliegue en `k8s/`. Distingue LIGHT de BLOCKCHAIN y datos funcionales de trazas de evaluación.
3. Antes de diseñar una API, función o módulo, busca una implementación equivalente. Explica qué se reutiliza, qué contrato cambia, cómo se migra el estado anterior y qué consumidores deben cambiar juntos. Si conviene un cambio transversal, aplícalo a las funcionalidades equivalentes.
4. Separa evidencia local, kind y Hetzner/K3s. Un test unitario, un documento o un SHA no prueban comportamiento desplegado. Consulta `docs/version.md`, `docs/releases.md`, `docs/next_releases.md` y `docs/backlog.md` cuando el diseño afecte alcance de release.

Al redactar un prompt de arquitectura, especifica objetivo, recorrido completo, invariantes, archivos de partida, casos LIGHT/BLOCKCHAIN, migración, criterios de aceptación y evidencia esperada. Si el usuario pide primero análisis, entrega propuesta y riesgos antes de editar. No incluyas instrucciones de commit, push o despliegue sin autorización expresa.
