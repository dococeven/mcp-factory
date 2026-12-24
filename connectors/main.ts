import { refuseStart, runConnector } from "#core/server/start.ts";
import { registry } from "./registry.ts";

const name = process.env["CONNECTOR"] ?? "";
const load = Object.hasOwn(registry, name) ? registry[name] : undefined;

if (load === undefined) refuseStart("CONNECTOR_missing_or_unknown");
else await runConnector((await load()).connector);
