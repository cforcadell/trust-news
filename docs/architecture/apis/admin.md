# Admin

## Description

`api/admin` manages OpenRouter customers, quotas and model recommendations. It also consumes Kafka events of responses to charge consumption to customers according to the invoiced services executed.

## Endpoints

- `GET /ai/openrouter/recommendations`: consult the OpenRouter catalog and return both the general ranking and three alternatives by component/validator LLM deployed: premium improvement, cost/capacity comparable option and savings option. For each one calculates its difference against the effective model on an explicit token sample. The optional `max_news_cost_usd` parameter limits the combined LLM cost of each scenario for an estimated five-assertion news; combinations that cannot be met are omitted, including the premium.
- `POST /clients`: create a quota client.
- `GET /clients`: client list, with optional filters by `status` and partial search by `name`.
- `GET /clients/{client_id}`: recovers quotas, consumption and customer status.
- `PATCH /clients/{client_id}`: Updates data, limits, status or consumption of a client.
- `DELETE /clients/{client_id}`: removes a customer from the quota collection.

## Shared configuration and quota contracts

- `GET /llm/components`, `GET /llm/components/{component}` and `PUT /llm/components/{component}` manage existing runtime component resources.
- `GET /llm/validators`, `GET /llm/validators/{validator_id}` and `PUT /llm/validators/{validator_id}` manage discovered validators.
- `GET /config/validator-type-weights` and `PUT /config/validator-type-weights` manage the v3 configuration; the GUI uses the existing Gateway component resource `consensus`, with `trust-admin`.
- `GET /internal/llm/overrides/{config_id:path}` retrieves service runtime overrides.
- `GET /internal/integrations/resolve` resolves a verified integration; `GET /internal/quotas/{client_id}` reads quota state and `PATCH /internal/quotas/{client_id}/consumed` updates supported counters.
- `POST /internal/quotas/{client_id}/reserve`, `POST /internal/quotas/{client_id}/consume` and `POST /internal/quotas/{client_id}/release` implement the human quota lifecycle. Integration operations use the existing corresponding `/internal/integrations/quotas/{client_id}/reserve`, `/consume` and `/release` paths.

These are internal contracts, not public paths to expose at the perimeter. See [S03](../../security/s03-api-integrations.md), [runtime precedence](../llm-runtime-configuration.md) and [consensus](../validator-summary.md). Human generation accounting uses operation identity and atomic transitions rather than charging the same generation again on its Kafka response.

## Daemons

- Consumer Kafka `consume_responses_for_quotas`: listen to `TOPIC_RESPONSES` with `group_id=gateway-quota-billing-group`. Processes response events, resolves the `client_id` associated with an order or post, and updates consumption counters in MongoDB for billable services.

## Initialisation

In `startup` opens connection to MongoDB, initializes collections of commands and quotas, creates indexes on `client_id`, `order_id` and `postId`, and launches Kafka consumer quotas in the background. In `shutdown` stops the consumer and closes MongoDB.

## Environment variables

- `MONGO_URI`: MongoDB complete URI. If it does not exist, it is built with `MONGO_APP_*` variables.
- `MONGO_DBNAME`: MongoDB database.
- `ORDERS_COLLECTION`: command collection used to solve customers.
- `QUOTAS_COLLECTION_NAME`: quotas / clients. collection
- `KAFKA_BROKER`: Kafka bootstrap server.
- `TOPIC_RESPONSES`: Topic with flow response events.
- `OPENROUTER_MODELS_URL`: OpenRouter model endpoint.
- `OPENROUTER_CHAT_COMPLETIONS_URL`: recommended plugin URL for setting up validators.
- `OPENROUTER_SITE_URL`: optional reference sent to OpenRouter.
- `OPENROUTER_APP_TITLE`: Optional title sent to OpenRouter.
