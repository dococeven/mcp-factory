"""Loads and validates the environment. Every problem is fatal and reported by name, never by value."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import SplitResult, unquote, urlsplit

type Env = Mapping[str, str]

LOOPBACK = frozenset({"localhost", "127.0.0.1"})
MIN_TOKEN_LENGTH = 32
# A shorter value would be found in ordinary text: redacting it would damage events, not redacting it
# would leak it.
MIN_SECRET_LENGTH = 8

# Any other OTEL_* variable is refused: some turn the export off or redirect it without a word.
_SUPPORTED_OTEL = frozenset(
    {
        "OTEL_EXPORTER_OTLP_ENDPOINT",
        "OTEL_EXPORTER_OTLP_HEADERS",
        "OTEL_EXPORTER_OTLP_HEADERS_FILE",
        "OTEL_SERVICE_NAME",
    }
)
_HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_PRINTABLE = re.compile(r"[\x21-\x7e]+")
_PRINTABLE_OR_SPACE = re.compile(r"[\x20-\x7e]+")
_COMMIT_SHA = re.compile(r"[0-9a-f]{40}")
_INTEGER = re.compile(r"[0-9]{1,6}")


@dataclass(frozen=True, slots=True)
class ConfigKey:
    """A key declared by a connector. A secret may also come from `<NAME>_FILE`."""

    name: str
    secret: bool


@dataclass(frozen=True, slots=True)
class ConfigProblem:
    variable: str
    reason: str


class ConfigError(Exception):
    """Carries variable names and reasons, never values (ADR-0007, invariant 1)."""

    def __init__(self, problems: Sequence[ConfigProblem]) -> None:
        super().__init__("invalid configuration")
        self.problems = tuple(problems)


@dataclass(frozen=True, slots=True)
class CoreConfig:
    auth_mode: str
    auth_token: str = field(repr=False)
    public_base_url: SplitResult
    otlp_logs_url: str
    otlp_headers: Mapping[str, str] = field(repr=False)
    startup_timeout_s: float
    fail_closed_after_s: float
    build_sha: str
    port: int
    # Values of the keys the connector declared, and nothing else.
    connector: Mapping[str, str] = field(repr=False)
    # Every loaded secret value, for redaction.
    secrets: tuple[str, ...] = field(repr=False)


def _parse_url(value: str) -> SplitResult | None:
    try:
        url = urlsplit(value)
        valid = url.scheme in {"http", "https"} and bool(url.hostname) and url.port != 0
    except ValueError:
        return None
    return url if valid and _PRINTABLE.fullmatch(value) else None


class _Reader:
    """Each method returns the value, or records a problem and returns None."""

    def __init__(self, env: Env) -> None:
        self._env = env
        self.problems: list[ConfigProblem] = []

    def fail(self, variable: str, reason: str) -> None:
        self.problems.append(ConfigProblem(variable, reason))

    def optional(self, name: str) -> str | None:
        """An empty variable counts as unset."""
        return self._env.get(name) or None

    def required(self, name: str) -> str | None:
        value = self.optional(name)
        if value is None:
            self.fail(name, "missing")
        return value

    def optional_secret(self, name: str) -> str | None:
        """Reads `<name>` or `<name>_FILE`; both set is an error."""
        file_variable = f"{name}_FILE"
        plain, path = self.optional(name), self.optional(file_variable)
        if path is None:
            return plain
        if plain is not None:
            self.fail(name, "set_twice_with_file")
            return None
        try:
            content = Path(path).read_text(encoding="utf-8").removesuffix("\n").removesuffix("\r")
        except OSError, UnicodeDecodeError:
            self.fail(file_variable, "unreadable")
            return None
        if not content:
            self.fail(file_variable, "empty")
            return None
        return content

    def required_secret(self, name: str) -> str | None:
        before = len(self.problems)
        value = self.optional_secret(name)
        if value is None and len(self.problems) == before:
            self.fail(name, "missing")
        return value

    def integer(self, name: str, low: int, high: int, default: int | None = None) -> int | None:
        value = self.required(name) if default is None else self.optional(name)
        if value is None:
            return default
        if _INTEGER.fullmatch(value) and low <= int(value) <= high:
            return int(value)
        self.fail(name, f"not_between_{low}_and_{high}")
        return None

    def url(self, name: str) -> SplitResult | None:
        value = self.required(name)
        if value is None:
            return None
        url = _parse_url(value)
        if url is None:
            self.fail(name, "not_an_http_url")
            return None
        if "@" in url.netloc or "?" in value or "#" in value:
            self.fail(name, "credentials_query_or_fragment_not_allowed")
            return None
        return url


def _parse_headers(raw: str) -> dict[str, str] | None:
    """The OTEL_EXPORTER_OTLP_HEADERS format: `name=value,name=value`, values percent-encoded."""
    headers: dict[str, str] = {}
    for part in raw.split(","):
        name, _, encoded = part.partition("=")
        name, value = name.strip(), unquote(encoded.strip())
        if (
            not _HEADER_NAME.fullmatch(name)
            or not _PRINTABLE_OR_SPACE.fullmatch(value)
            or value != value.strip()
        ):
            return None
        headers[name] = value
    return headers


def _header_secrets(headers: Mapping[str, str]) -> list[str]:
    """A value is often `<scheme> <credential>`: the credential alone must be redacted too."""
    return [part for value in headers.values() for part in (value, *value.split()[1:])]


def _read_auth_token(reader: _Reader) -> str | None:
    mode = reader.required("AUTH_MODE")
    if mode == "oauth":
        reader.fail("AUTH_MODE", "mode_not_implemented")
        return None
    if mode is not None and mode != "token":
        reader.fail("AUTH_MODE", "unknown_mode")
    token = reader.required_secret("AUTH_TOKEN")
    if token is None:
        return None
    if len(token) < MIN_TOKEN_LENGTH:
        reader.fail("AUTH_TOKEN", f"shorter_than_{MIN_TOKEN_LENGTH}_characters")
    elif not _PRINTABLE.fullmatch(token):
        # Could never match an Authorization header.
        reader.fail("AUTH_TOKEN", "not_printable_ascii")
    return token


def _read_public_url(reader: _Reader) -> SplitResult | None:
    url = reader.url("PUBLIC_BASE_URL")
    if url is not None and url.scheme != "https" and url.hostname not in LOOPBACK:
        reader.fail("PUBLIC_BASE_URL", "https_required")
    return url


def _read_otlp(reader: _Reader, env: Env, service_name: str) -> tuple[str | None, dict[str, str]]:
    for variable in sorted(env):
        if variable.startswith("OTEL_") and variable not in _SUPPORTED_OTEL and env[variable]:
            reader.fail(variable, "not_supported")
    declared = reader.optional("OTEL_SERVICE_NAME")
    if declared is not None and declared != service_name:
        reader.fail("OTEL_SERVICE_NAME", "not_mcp_connector_name")

    endpoint = reader.url("OTEL_EXPORTER_OTLP_ENDPOINT")
    logs_url = None if endpoint is None else f"{endpoint.geturl().removesuffix('/')}/v1/logs"
    raw = reader.optional_secret("OTEL_EXPORTER_OTLP_HEADERS")
    headers = {} if raw is None else _parse_headers(raw)
    if headers is None:
        reader.fail("OTEL_EXPORTER_OTLP_HEADERS", "malformed")
        return logs_url, {}
    if any(len(secret) < MIN_SECRET_LENGTH for secret in _header_secrets(headers)):
        reader.fail("OTEL_EXPORTER_OTLP_HEADERS", f"value_shorter_than_{MIN_SECRET_LENGTH}_characters")
    return logs_url, headers


def _read_connector_keys(reader: _Reader, keys: Sequence[ConfigKey]) -> tuple[dict[str, str], list[str]]:
    values: dict[str, str] = {}
    secrets: list[str] = []
    for key in keys:
        value = reader.required_secret(key.name) if key.secret else reader.required(key.name)
        if value is None:
            continue
        values[key.name] = value
        if key.secret:
            secrets.append(value)
            if len(value) < MIN_SECRET_LENGTH:
                reader.fail(key.name, f"shorter_than_{MIN_SECRET_LENGTH}_characters")
            elif value.strip() != value:
                # Redaction looks for the exact value: it would miss the real secret inside this one.
                reader.fail(key.name, "surrounding_whitespace")
    return values, secrets


def load_config(env: Env, connector_name: str, keys: Sequence[ConfigKey]) -> CoreConfig:
    """Returns a valid configuration, or raises one ConfigError that lists every problem."""
    reader = _Reader(env)
    auth_token = _read_auth_token(reader)
    public_base_url = _read_public_url(reader)
    otlp_logs_url, otlp_headers = _read_otlp(reader, env, f"mcp-{connector_name}")
    startup_timeout = reader.integer("OBS_STARTUP_TIMEOUT_S", 5, 120)
    fail_closed_after = reader.integer("OBS_FAIL_CLOSED_AFTER_S", 30, 600)
    build_sha = reader.required("BUILD_SHA")
    if build_sha is not None and not _COMMIT_SHA.fullmatch(build_sha):
        reader.fail("BUILD_SHA", "not_40_hexadecimal_characters")
    port = reader.integer("PORT", 1, 65_535, default=8080)
    connector_values, connector_secrets = _read_connector_keys(reader, keys)

    if (
        reader.problems
        or auth_token is None
        or public_base_url is None
        or otlp_logs_url is None
        or startup_timeout is None
        or fail_closed_after is None
        or build_sha is None
        or port is None
    ):
        raise ConfigError(reader.problems)

    return CoreConfig(
        auth_mode="token",
        auth_token=auth_token,
        public_base_url=public_base_url,
        otlp_logs_url=otlp_logs_url,
        otlp_headers=otlp_headers,
        startup_timeout_s=startup_timeout,
        fail_closed_after_s=fail_closed_after,
        build_sha=build_sha,
        port=port,
        connector=connector_values,
        secrets=(auth_token, *_header_secrets(otlp_headers), *connector_secrets),
    )
