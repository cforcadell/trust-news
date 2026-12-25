<a id="s07a--transporte-kafka-cifrado"></a>
# S07a - Kafka transport encrypted

S07a uses TLS for customer list (9092), KRat list (9093), Python and Kafdrop customers. Customers check the CA and the name `kafka.infra.svc.cluster.local`. S07b is deferred: there is no client identity, no action / topic ACL or event idemptency guarantee. The broker continues to allow for the automatic creation of topics up to S07b.

<a id="contrato-único-de-despliegue"></a>
## unique contract of deployment

| Recurso | Namespace | Claves |
| --- | --- | --- |
| `s07a-kafka-broker` | `infra` | `broker.p12`, `ca.crt`, `KEYSTORE_PASSWORD`, `kafdrop.properties` |
| `s07a-kafka-ca` | `apis` | `ca.crt` |

All customers use `KAFKA_SECURITY_PROTOCOL=SSL`, `KAFKA_CA_FILE=/etc/kafka-tls/ca.crt` and the complete DNS bootstrap. The two Skaffold profiles give back the same Deployments and StatefulSet. It just changes the provision of the Secrets.

### kind

With the PKI S03 directory existing outside the repository:

```bash
python3 scripts/security/s03_local_pki.py --output-dir /tmp/s03-kind-pki
python3 scripts/security/s07a_local_kafka_tls.py --pki-dir /tmp/s03-kind-pki
skaffold run -p infra-basic
kubectl rollout status deployment/keycloak -n infra
skaffold run -p apis-frontend
```

The script reuses the local CA S03 and creates a Kafka certificate with SAN for the Service and the pod KRalt. The PKCS12 remains outside the repository; the overlay contains a link to the PKCS12, the public CA and the local `.env`, all ignored by Git. Kustomize generates both Secrets. `infra` includes Kafdrop and `infra-basic` no. If you change the CA or certificate, remove the external pair `infra-kafka.p12` / `kafka-tls.env` and the link, regenerate and restart customers after reconciling the Secrets. Not rotate just one of the two files.

Skaffold profiles now include the complete S03 execution configuration, also when recreating the Deployments. The first deployment requires reconciling Keycloak customers and generating local `s03-client.env` before `apis-frontend`; follow [S03 with Skaffold](s03-skaffold.md). No mandatory phases are needed after each deployment.

### Hetzner/K3s

The operator issues the Kafka certificate from his private CA. It should include SAN `kafka.infra.svc.cluster.local` and `kafka-0.kafka.infra.svc.cluster.local`, use `serverAuth` and proven validity. With a PKCS12 `broker.p12`, the CA `ca.crt` and a private `kafka-tls.env` file with `KEYSTORE_PASSWORD=<contraseña del PKCS12>`, follow the [Secrets de Hetzner](../deploy/secrets-hetzner.md) engine from the host with K3s context. `kubectl create secret generic` does not allow to combine `--from-file` and `--from-env-file` in an invocation; the engine consists of both origins before applying the Secret.

```bash
bash scripts/create-secrets.sh --phase infra
bash scripts/check_configured_secrets.sh --phase infra
# Después de infra-prod y de reconciliar los clients S03 de Keycloak:
bash scripts/create-secrets.sh --phase apis
bash scripts/check_configured_secrets.sh --phase apis
```

Run commands only after checking the K3s context and the SAN. The code and the mounted routs are identical to kind. The passage from `PLAINTEXT` to TLS requires a coordinated cut of the broker and the customers; keep a protected copy of the Secrets and the previous manifesto for operational rollback.

Before deploying `infra-prod`, run from the SHA candidate `bash scripts/check_configured_secrets.sh --phase infra` checkout; this phase validates the Broker Secret, its CA and the PKCS12 certificate. After reconciling S03 and before `apis-frontend-prod`, run `bash scripts/check_configured_secrets.sh --phase apis`; this phase also checks `apis/s07a-kafka-ca` and that its CA matches that of the broker. Both phases validate the validity of CA and certificate, password, SAN, `serverAuth` and certificate chain. GitLab repeats the corresponding phase in preflight and just before deployment.

<a id="aceptación-por-entorno"></a>
## Environmental acceptance

In each environment, check that Kafka and customers are Ready, that a TLS producer / consumer produces and reads the same message with CA and verified hostname, that a `PLAINTEXT` connection to 9092 port fails, that Kafdrop access the broker and that the E2E authenticated LIGHT / SMART works without Kafka errors. Register order and effect identifiers in the coupon, not including secrets. Success in kind does not credit Hetzner.

E2E of reproductable transport from any Python pod with `kafka-python`, `KAFKA_CA_FILE` and access to the broker:

```bash
kubectl -n apis exec -i deployment/news-handler -c news-handler -- python - < tests/e2e/kafka_tls_transport.py
```

The engine creates a unique name topic, checks TLS production / consumption and `PLAINTEXT` rejection, and eliminates the topic in `finally`. Use the Kubernetes context for each environment.

<a id="evidencia-kind-del-09-11-2026"></a>
### kind evidence of 09-11-2026

- `s07a-kafka-broker` and `s07a-kafka-ca` generated by Kustomize from local overlay; Kafka and all the client Deployments were left Ready in the TLS review. Kafdrop showed `fake_news_responses`.
- E2E Kafka from the News Handler container: produce and consume the same message with CA and verified hostname, PASS. The `PLAINTEXT` client was rejected, PASS. The `s07a_tls_e2e_edf09009de4b` temporary topic was removed.
- The list KRat 9093 responded TLSv1.3 `TLS_AES_256_GCM_SHA384`; CA verification and host of the pod, OK.
- Focus suite: 55 correct tests; local reins and prod of correct customers and broker. The authenticated functional flow LIGHT / SMART was pending after this execution. Hetzner / K3s was not deployed or accepted; local kubeconfig only contains `kind-trust-news`.

<a id="confirmación-posterior"></a>
### Subsequent confirmation

- 11-11-2026: the user confirms that S07a E2E-authenticated functional LIGHT / SMART were overtaken in kind. Hetzner / K3s remains pending; this local confirmation does not constitute acceptance of preproduction.
