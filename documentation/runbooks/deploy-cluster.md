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
2. **Isolation test, before any connector.** Proves invariant 2 of ADR-0015. Record every command and its result as Story evidence, with each address replaced by a placeholder (`<other-namespace-service>`, `<node>`, `<api-service>`, `<api-endpoint>`, `<collector>`) and each test kept under its name, so the evidence stays identifiable without naming the cluster (ADR-0009).
   - **Outbound**, from a throwaway pod in the namespace. Must fail: a service of another namespace on its own port *and* on TCP 443; a node address on TCP 443 and on the kubelet port; the cluster API through its in-cluster service address and through its endpoint address and port. Must succeed: the collector's OTLP port and an external HTTPS site. A test on TCP 443 matters because the internet allowance is on that port: a check on another port can pass while TCP 443 still reaches inside the cluster.
   - **Positive control for each must-fail test.** Run the same command against the same destination from a source the policy does not restrict (a pod in another namespace, or the node), and confirm that the destination answers. Then record whether the test from the namespace timed out or was refused. Only a timeout is consistent with a policy drop. A refused connection means the packet got through and nothing listened, so it does not prove isolation: change the destination or port and test again.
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
- Suspected credential leak: revoke the vendor credential first, then delete the Secret. To restore the connector afterwards, follow the next section, including its vendor-credential step.

## Restore after containment, and rotate the connector auth token

Use after a suspected leak of the token Claude sends or of the vendor credential (once the containment steps above are done), or on a planned rotation of the token. In `oauth` mode tokens come from the identity provider: revoke them there instead.

1. Generate a new random token of at least 32 characters (ADR-0004) into a file, and create or replace the connector's auth Secret from that file as in step 3.
2. **If containment revoked the vendor credential**: create a replacement in the vendor's account, read-only as in step 9 (ADR-0005), into a file, and create the vendor Secret again from that file as in step 3. Delete the file. Without this step the restored connector starts with a revoked or missing credential and its tool calls fail.
3. Bring the connector back with the new token:
   - **After containment** (Deployment scaled to zero, ingress route deleted): run `helm upgrade --install` again with the same private values file. This restores the replica count and the ingress route, and the new pods read the new Secrets. Do not expose the connector before the new Secrets of steps 1 and 2 exist.
   - **Planned rotation** (connector running): restart the Deployment, because pods read the token at start-up and keep the old value until restarted.
4. Wait until the rollout is complete: the rollout status reports success and no pod of the previous ReplicaSet remains. Until then an old pod can still accept the old token, so do not run the checks below earlier.
5. Find the new `server_started` event in Grafana with the deployed build SHA (step 6); after step 2, it must report the vendor credential as read-only (ADR-0005, invariant 4).
6. Check from outside that `/mcp` returns 401 with the old token.
7. In Claude, remove the custom connector and add it again with the new token; list the tools and call one, and find its `tool_completed` event in Grafana.
8. Delete the token file. Record the time of the rotation and the results of steps 4 to 7 as evidence; never the token or the vendor credential.

## Evidence to record for the Story transition

Build SHA and image digest; results of the isolation test (outbound with positive controls and timeout or refusal, policy review, inbound), addresses replaced by placeholders; time and query of the Grafana checks; results of the exposure checks. Identifiers only, no address.
