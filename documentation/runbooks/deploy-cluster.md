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
2. **Isolation test, before any connector.** Proves invariant 2 of ADR-0015. Record every command and its result as Story evidence.
   - **Outbound**, from a throwaway pod in the namespace. Must fail: a service of another namespace on its own port *and* on TCP 443; a node address on TCP 443 and on the kubelet port; the cluster API through its in-cluster service address and through its endpoint address and port. Must succeed: the collector's OTLP port and an external HTTPS site. A test on TCP 443 matters because the internet allowance is on that port: a check on another port can pass while TCP 443 still reaches inside the cluster.
   - **Policy review.** Read the applied egress policy and check that the exceptions of the TCP 443 rule cover the cluster's pod, service and node address ranges and the cluster API endpoint. Do not accept the result of the outbound test until this matches.
   - **Inbound.** Start a throwaway listener in the namespace with the connector's labels and port. Must fail: a connection from a throwaway pod in another namespace, and from a pod of the namespace that is not the ingress controller. Must succeed: a request through the ingress controller.
3. **Secrets.** Create the connector's Secrets by hand from files; never from command-line literals that end up in shell history.
4. **Image.** Build from the tagged commit on the owner's side, push, note the digest.
5. **Dummy connector first.** `helm upgrade --install` with the private values file and the dummy `ping` connector. No vendor credential yet.
6. **Observability gate (ADR-0013).** The pod must reach Ready only after the collector accepted `server_started`. Find that event in Grafana with the deployed build SHA.
7. **Exposure checks.** From outside: `/mcp` without credentials returns 401; the health path is not routed. In `oauth` mode the protected-resource metadata required by the protocol (RFC 9728: `/.well-known/oauth-protected-resource` and its form suffixed with the resource path) answers without credentials. Any other path returns 404.
8. **Claude.** Add the custom connector with the public address; list and call `ping`; find `tool_completed` in Grafana.
9. **Real connector.** Create the read-only vendor credential, store it as a Secret, deploy the real connector, repeat steps 6 to 8 for each tool.

## Stop and rollback

- Remove exposure: delete the ingress route.
- Stop: scale the Deployment to zero.
- Suspected credential leak: revoke the vendor credential first, then delete the Secret.

## Rotate the connector auth token

Use after a suspected leak of the token Claude sends (once the containment steps above are done) or on a planned rotation. In `oauth` mode tokens come from the identity provider: revoke them there instead.

1. Generate a new random token of at least 32 characters (ADR-0004) into a file, and create or replace the connector's auth Secret from that file as in step 3.
2. Restart the Deployment: pods read the token at start-up and keep the old value until restarted.
3. Find the new `server_started` event in Grafana with the deployed build SHA (step 6).
4. Check from outside that `/mcp` returns 401 with the old token.
5. In Claude, remove the custom connector and add it again with the new token; list the tools and call one, and find its `tool_completed` event in Grafana.
6. Delete the token file. Record the time of the rotation and the results of steps 3 to 5 as evidence; never the token.

## Evidence to record for the Story transition

Build SHA and image digest; results of the isolation test (outbound, policy review, inbound); time and query of the Grafana checks; results of the exposure checks. Identifiers only, no address.
