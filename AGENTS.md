<a id="instrucciones-de-desarrollo-de-assermetry"></a>
# Assermetry Development Instructions

- All development must use reusable execution engines; never write code for a single specific case.
- Do not commit or push without the owner's explicit authorization.
- Before designing or implementing, inspect similar repository solutions and preserve their contracts and patterns. If a cross-cutting change is better, apply it consistently to equivalent functionality.
- Avoid spaghetti code and duplicate functions or modules. Adapt an existing implementation before introducing another one.

<a id="frontend-y-perímetro"></a>
## Frontend and Perimeter

- Keep the static GUI under `/gui/`, public APIs under `/backend`, and Keycloak under `/auth` through the existing Gateway. Do not introduce new namespaces, HTTP methods, or authentication paths.
- Preserve OIDC `TrustNewsWeb`, refresh, logout, server permissions, organization isolation, backend capabilities, and LIGHT/BLOCKCHAIN modes.
- Do not store content, evidence, or tokens in persistent browser storage. Language, theme, and menu preferences may persist; drafts remain in memory and are cleared on logout.
- The owner's four Cloudflare BLOCK rules are mandatory invariants, including the independence of BLOCK 1. Their canonical expressions are in [docs/security/cloudflare-ux2-constraints.md](docs/security/cloudflare-ux2-constraints.md). No frontend may require changing them.
- Do not include skills, tests, fixtures, credentials, private configuration, or development files in the Nginx artifact served under `/gui/`.
- Consult [.agents/skills/assermetry-frontend/SKILL.md](.agents/skills/assermetry-frontend/SKILL.md) for design, navigation, invariants, and tests.

<a id="documentacion"></a>
## Documentation

Use English by default, unless explicitly instructed otherwise.
