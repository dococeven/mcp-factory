# Deployment on the Kubernetes cluster

Applies ADR-0015. **Draft, not validated**: every step is to be checked and corrected by the feasibility Story on the real cluster. Nothing here names the cluster, its domain, its registry or its namespaces: those values are private (ADR-0009, ADR-0011).

## What lives where

| Item | Location |
|---|---|
| Generic Helm chart (`deploy/chart/`), Dockerfile | this repository |
| Values file: host name, image digest, secret names, collector address | owner's private repository |
| Vendor credential, connector auth secret | Kubernetes Secrets, created by the owner by hand |
| Image | owner's private registry, built from a tagged commit |

## To verify on the cluster before the first deployment

- The network plugin enforces NetworkPolicy (some do not; a policy that is not enforced protects nothing).
- How the ingress controller's pods are selected, for the ingress rule of the policy.
- The collector's service name, namespace and OTLP port, for the egress rule and the `OTEL_*` values.
- Whether the ingress applies body-size and time limits compatible with MCP Streamable HTTP.
- The registry and how the namespace pulls from it.

## Steps

1. **Namespace.** Create a namespace used only by mcp-factory. Apply the default-deny NetworkPolicy and the three allowances of ADR-0015 (ingress controller in; DNS, collector and TCP 443 out).
2. **Isolation test, before any connector.** From a throwaway pod in the namespace, confirm that a service of another namespace and the cluster API are unreachable, and that the collector and an external HTTPS site are reachable. Record the commands and results as Story evidence.
3. **Secrets.** Create the connector's Secrets by hand from files; never from command-line literals that end up in shell history.
4. **Image.** Build from the tagged commit on the owner's side, push, note the digest.
5. **Dummy connector first.** `helm upgrade --install` with the private values file and the dummy `ping` connector. No vendor credential yet.
6. **Observability gate (ADR-0013).** The pod must reach Ready only after the collector accepted `server_started`. Find that event in Grafana with the deployed build SHA.
7. **Exposure checks.** From outside: `/mcp` without credentials returns 401; the health path is not routed; any other path returns 404.
8. **Claude.** Add the custom connector with the public address; list and call `ping`; find `tool_completed` in Grafana.
9. **Real connector.** Create the read-only vendor credential, store it as a Secret, deploy the real connector, repeat steps 6 to 8 for each tool.

## Stop and rollback

- Remove exposure: delete the ingress route.
- Stop: scale the Deployment to zero.
- Suspected credential leak: revoke the vendor credential first, then delete the Secret.

## Evidence to record for the Story transition

Build SHA and image digest; result of the isolation test; time and query of the Grafana checks; results of the exposure checks. Identifiers only, no address.
