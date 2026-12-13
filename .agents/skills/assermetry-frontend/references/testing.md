# Pruebas

Ejecutar `node --check` sobre los scripts GUI, `node --test tests/frontend/unit/*.test.js`, `node tests/frontend/e2e/run-regression.js --validate` y `git diff --check`. Para visuales usar navegador real en escritorio y móvil con datos sintéticos sin costes; inspeccionar consola, red, foco, overflow, tema claro/oscuro y ES/EN. La E2E real de `tests/frontend/e2e/README.md` puede crear órdenes y consumir LLM/blockchain: sólo en campaña autorizada con cuota y limpieza.

Comprobar rutas y métodos estáticamente; las cuatro reglas reales, certificado válido/ausente/revocado y Security Events requieren pruebas autorizadas contra el borde antes de GO de despliegue. Los mocks no acreditan el perímetro real.
