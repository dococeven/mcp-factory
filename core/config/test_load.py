from pathlib import Path

import pytest

from core.config.load import ConfigError, ConfigKey, CoreConfig, load_config
from core.testing.connector import sample
from core.testing.harness import HEADER_SECRET, TOKEN, valid_env

FAKE = "fake-value-that-must-not-appear"


def load(**changes: str) -> CoreConfig:
    return load_config({**valid_env(sample, "http://127.0.0.1:4318/"), **changes}, sample.name, sample.config)


def problems(**changes: str) -> set[tuple[str, str]]:
    with pytest.raises(ConfigError) as caught:
        load(**changes)
    return {(problem.variable, problem.reason) for problem in caught.value.problems}


def test_loads_a_valid_configuration() -> None:
    config = load(OTEL_SERVICE_NAME="mcp-sample", OTEL_EXPORTER_OTLP_HEADERS="")
    assert config.otlp_logs_url == "http://127.0.0.1:4318/v1/logs"
    assert config.port == 8080
    assert config.connector == {
        "SAMPLE_API_KEY": "test-value-of-sample_api_key",  # pragma: allowlist secret
        "SAMPLE_REGION": "test-value-of-sample_region",
    }
    assert config.secrets == (TOKEN, "test-value-of-sample_api_key")


def test_redacts_a_header_value_and_its_credential() -> None:
    config = load()
    assert config.otlp_headers == {"authorization": f"Bearer {HEADER_SECRET}"}
    assert {f"Bearer {HEADER_SECRET}", HEADER_SECRET} <= set(config.secrets)


def test_its_representation_shows_no_secret() -> None:
    config = load()
    assert [secret for secret in config.secrets if secret in repr(config)] == []


def test_a_connector_receives_only_the_keys_it_declares() -> None:
    assert "OTHER_API_KEY" not in load(OTHER_API_KEY=FAKE).connector


def test_reports_every_problem_at_once_without_any_value() -> None:
    with pytest.raises(ConfigError) as caught:
        load_config({"AUTH_MODE": FAKE, "PORT": FAKE, "BUILD_SHA": FAKE}, "sample", sample.config)
    assert {problem.variable for problem in caught.value.problems} == {
        "AUTH_MODE",
        "AUTH_TOKEN",
        "PUBLIC_BASE_URL",
        "OTEL_EXPORTER_OTLP_ENDPOINT",
        "OBS_STARTUP_TIMEOUT_S",
        "OBS_FAIL_CLOSED_AFTER_S",
        "BUILD_SHA",
        "PORT",
        "SAMPLE_API_KEY",
        "SAMPLE_REGION",
    }
    assert FAKE not in f"{caught.value} {caught.value.problems}"


@pytest.mark.parametrize(
    ("variable", "value", "reason"),
    [
        ("AUTH_MODE", "oauth", "mode_not_implemented"),
        ("AUTH_MODE", "none", "unknown_mode"),
        ("AUTH_TOKEN", "x" * 31, "shorter_than_32_characters"),
        ("AUTH_TOKEN", "x" * 32 + " é", "not_printable_ascii"),
        ("PUBLIC_BASE_URL", "http://example.com", "https_required"),
        ("PUBLIC_BASE_URL", "example.com", "not_an_http_url"),
        ("PUBLIC_BASE_URL", "https://[broken", "not_an_http_url"),
        ("PUBLIC_BASE_URL", "https://example.com:99999", "not_an_http_url"),
        ("PUBLIC_BASE_URL", "https://user@example.com", "credentials_query_or_fragment_not_allowed"),
        ("OTEL_EXPORTER_OTLP_ENDPOINT", "ftp://127.0.0.1", "not_an_http_url"),
        ("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1/?a=b", "credentials_query_or_fragment_not_allowed"),
        ("OTEL_EXPORTER_OTLP_HEADERS", "no-equal-sign", "malformed"),
        ("OTEL_EXPORTER_OTLP_HEADERS", "a=long-enough%0Avalue", "malformed"),
        ("OTEL_EXPORTER_OTLP_HEADERS", "authorization=%20Bearer%20long-enough", "malformed"),
        ("OTEL_EXPORTER_OTLP_HEADERS", "authorization=Bearer%20short", "value_shorter_than_8_characters"),
        ("OTEL_SERVICE_NAME", "mcp-other", "not_mcp_connector_name"),
        ("OTEL_SDK_DISABLED", "true", "not_supported"),
        ("OTEL_EXPORTER_OTLP_LOGS_ENDPOINT", "http://127.0.0.1", "not_supported"),
        ("OBS_STARTUP_TIMEOUT_S", "4", "not_between_5_and_120"),
        ("OBS_FAIL_CLOSED_AFTER_S", "601", "not_between_30_and_600"),
        ("OBS_FAIL_CLOSED_AFTER_S", "٣٠", "not_between_30_and_600"),
        ("BUILD_SHA", "abc", "not_40_hexadecimal_characters"),
        ("PORT", "0", "not_between_1_and_65535"),
        ("SAMPLE_API_KEY", "seven77", "shorter_than_8_characters"),
        ("SAMPLE_API_KEY", " long-enough", "surrounding_whitespace"),
        ("SAMPLE_API_KEY", "long-enough\n", "surrounding_whitespace"),
    ],
)
def test_refuses(variable: str, value: str, reason: str) -> None:
    assert problems(**{variable: value}) == {(variable, reason)}


def test_a_value_that_is_not_secret_may_be_short() -> None:
    assert load(SAMPLE_REGION="eu").connector["SAMPLE_REGION"] == "eu"


def test_reads_a_secret_from_a_file_without_its_final_newline(tmp_path: Path) -> None:
    file = tmp_path / "secret"
    file.write_bytes(b"secret-from-file\r\n")
    config = load(SAMPLE_API_KEY="", SAMPLE_API_KEY_FILE=str(file))
    assert config.connector["SAMPLE_API_KEY"] == "secret-from-file"  # pragma: allowlist secret


def test_removes_only_one_final_newline_from_a_file(tmp_path: Path) -> None:
    file = tmp_path / "secret"
    file.write_bytes(b"x" * 32 + b"\n\n")
    assert problems(AUTH_TOKEN="", AUTH_TOKEN_FILE=str(file)) == {("AUTH_TOKEN", "not_printable_ascii")}
    assert problems(SAMPLE_API_KEY="", SAMPLE_API_KEY_FILE=str(file)) == {
        ("SAMPLE_API_KEY", "surrounding_whitespace")
    }


def test_refuses_a_secret_given_twice_or_an_unusable_file(tmp_path: Path) -> None:
    empty, binary = tmp_path / "empty", tmp_path / "binary"
    empty.write_text("\n")
    binary.write_bytes(b"\xff\xfe\xff")
    assert problems(AUTH_TOKEN_FILE=str(empty)) == {("AUTH_TOKEN", "set_twice_with_file")}
    for path, reason in ((empty, "empty"), (binary, "unreadable"), (tmp_path / "absent", "unreadable")):
        assert problems(AUTH_TOKEN="", AUTH_TOKEN_FILE=str(path)) == {("AUTH_TOKEN_FILE", reason)}


def test_a_key_that_is_not_secret_has_no_file_variant(tmp_path: Path) -> None:
    keys = (ConfigKey("SAMPLE_REGION", secret=False),)
    env = {
        **valid_env(sample, "http://127.0.0.1:4318"),
        "SAMPLE_REGION": "",
        "SAMPLE_REGION_FILE": str(tmp_path),
    }
    with pytest.raises(ConfigError) as caught:
        load_config(env, "sample", keys)
    assert [problem.reason for problem in caught.value.problems] == ["missing"]
