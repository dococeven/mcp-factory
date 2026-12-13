# ADR-0015 — Connectors run on the owner's Kubernetes cluster, in an isolated namespace

**Status**: `active`
**Date**: 2026-12-13
**Introduced by**: `CVN-N016-EA` / decision before the first deployment Story
**Supersedes**: ADR-0003

---

## Context

ADR-0003 placed connectors on a home NAS behind an outbound tunnel, to keep vendor credentials at home and avoid opening the home network. Preparing the first deployment showed that everything this required had to be built and was partly unverified: a tunnel provider account, a tunnel from a container on the NAS, and an authenticated path from the NAS to the observability collector, which ADR-0013 makes a precondition for running. The owner already operates a Kubernetes cluster that serves public HTTPS with managed certificates, runs the collector, Loki and Grafana, and deploys with Helm.

The cluster also runs the owner's other systems. A connector is an internet-facing service: placing it next to them is acceptable only if it is isolated from them.

ADR-0006 rejected publishing an image to a registry, because a registry is a release pipeline to protect, and kept the build on the deployment machine. A cluster does not build images on its nodes, so this ADR amends that rejected alternative for the cluster target: the owner builds the image from a tagged commit and pushes it to a private registry, outside this repository. The invariants of ADR-0006 are unchanged: no workflow of this repository builds, publishes or pushes an image, and nothing in it names the registry.

## Decision

Each connector is deployed on the owner's Kubernetes cluster as its own Deployment, in a namespace dedicated to mcp-factory and isolated from every other workload. The cluster's ingress and certificate management provide the public HTTPS address; the collector is reached inside the cluster. This repository contains a generic Helm chart with no host name and no secret; deployment values live in the owner's private repository. Images are built from a tagged commit outside this repository and pulled by digest. The NAS remains a fallback target.

## Invariants

- **Invariant 1**: Connectors run in a namespace used by nothing else. No connector is deployed in a namespace shared with another system.
- **Invariant 2**: A default-deny NetworkPolicy applies to the namespace. Ingress is allowed only from the ingress controller to the connector port. Egress is allowed only to cluster DNS, to the collector's OTLP port, and to TCP 443 on addresses outside the cluster; all other egress to another namespace, to the node network and to the cluster API is denied, on every port including TCP 443. The DNS and collector allowances are the only exceptions to that denial, each limited to its own destination and port. The TCP 443 allowance is an address-range rule whose exceptions cover at least the pod, service and node address ranges and the cluster API endpoint; if the network plugin does not apply address-range rules to traffic bound for the cluster API, a plugin-specific policy denies it. The isolation test of the runbook proves each denial, inbound and outbound, before a connector is deployed.
- **Invariant 3**: Restriction to the vendor's hosts is enforced in the application by the shared HTTP client (ADR-0002), because a standard NetworkPolicy cannot filter by host name. A cluster-level host filter may be added; it does not replace the application check.
- **Invariant 4**: Pods run with `automountServiceAccountToken: false`, as non-root, with a read-only root filesystem, all capabilities dropped, the runtime default seccomp profile, no host mounts, and CPU and memory requests and limits.
- **Invariant 5**: Credentials are Kubernetes Secrets created by the owner outside this repository and mounted as files. No secret value, host name, namespace name of another system, registry address or cluster name appears in this repository (ADR-0009, ADR-0011).
- **Invariant 6**: The Helm chart in this repository is generic: host name, image reference, secret names and collector address are required values with no default. The values file is private.
- **Invariant 7**: The image is built from a tagged commit by the owner's private pipeline or machine and referenced by digest. No workflow in this repository builds or pushes an image (ADR-0006).
- **Invariant 8**: Only the MCP endpoint and the metadata the protocol requires are routed from the internet; the health endpoint is reachable only inside the cluster.
- **Invariant 9**: One connector, one Deployment, one Secret, one public path, one service name `mcp-<connector>` (ADR-0014).
- **Invariant 10**: `connectors/*/src/tools/` and `connectors/*/src/client/` do not import the HTTP framework, so a connector can move to another host.
- **Invariant 11**: `deploy/` carries the isolation controls of this ADR and is a sensitive path: a PR that changes it needs a plan dossier with a `PASSED` verdict (ADR-0010, invariant 3) and a committee `pr_review` session (ADR-0012, invariant 3), checked by guardrails G3 and G5.

## Alternatives rejected

- **Home NAS behind an outbound tunnel (ADR-0003)**: keeps credentials at home, but needs a tunnel and an external path to the collector that do not exist, and ties availability to the home connection. Kept as a fallback, see `documentation/runbooks/fallback-synology.md`.
- **Same namespace as the owner's other services**: simplest to deploy, but a compromised connector would sit on the same network as unrelated systems and their secrets.
- **Serverless hosting**: credentials and traffic with a third party, and no access to the observability chain.

## Consequences

- **Positive**: Public HTTPS, certificates, observability and deployment tooling already exist; three open questions disappear (tunnel choice, tunnel on the NAS, NAS-to-collector path); ADR-0013 is satisfied by an in-cluster hop.
- **Negative**: Vendor credentials are stored at the cluster's hosting provider, not at home. An internet-facing service now runs on the same cluster as the owner's other systems, so the isolation invariants are load-bearing and must be tested. An image registry is needed: a private registry fed by the owner is now part of the supply chain that ADR-0006 tried to avoid, and must be access-controlled and pulled from by digest only.
- **Neutral**: Deployment values and the build move to the owner's private side; this repository stays free of secrets and of CI that deploys.

## Rollback

Delete the ingress route to remove exposure immediately; scale the Deployment to zero; delete the Secret and revoke the vendor credential. To leave the cluster, deploy the same image on the fallback target.

## References

- Design: `documentation/design/factory.md`
- Runbook: `documentation/runbooks/deploy-cluster.md`
- Index: `documentation/adr/index.md`
