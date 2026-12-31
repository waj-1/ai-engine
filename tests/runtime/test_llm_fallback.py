"""Unit tests for the content-filter fallback helpers in runtime.llm_fallback.

Covers both pure helpers:

- `is_content_filter_error`: detection from `.code`, from `body.code`, from
  `body.error.code`, and from marker text in the exception message.
- `content_filter_fallback_model`: preference for a distinct `model_light`,
  the Gemini fallback for OpenAI-family main models, and `None` otherwise.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from runtime.llm_fallback import (
    content_filter_fallback_model,
    is_content_filter_error,
)

GEMINI_LIGHT_MODEL = "gemini-test-light"


class _ProviderError(Exception):
    """Exception shaped like a provider SDK error (`code` and `body`)."""

    def __init__(
        self,
        message: str = "",
        *,
        code: Any = None,
        body: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.body = body


@pytest.fixture(autouse=True)
def _configured_light_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin the Gemini fallback model name so assertions do not depend on env."""
    monkeypatch.setattr(
        "runtime.llm_fallback.AGENT_CONFIG",
        SimpleNamespace(light_model=GEMINI_LIGHT_MODEL),
    )


def _gemini_fallback(temperature: float = 0.2) -> dict[str, Any]:
    return {
        "provider": "google_genai",
        "model_string": GEMINI_LIGHT_MODEL,
        "temperature": temperature,
    }


# ---------------------------------------------------------------------------
# is_content_filter_error
# ---------------------------------------------------------------------------


def test_code_attribute_identifies_content_filter_error() -> None:
    exc = _ProviderError("bad request", code="content_filter")

    assert is_content_filter_error(exc) is True


def test_body_code_identifies_content_filter_error() -> None:
    exc = _ProviderError("bad request", body={"code": "content_filter"})

    assert is_content_filter_error(exc) is True


def test_body_error_code_identifies_content_filter_error() -> None:
    exc = _ProviderError(
        "bad request",
        body={"error": {"code": "content_filter", "message": "filtered"}},
    )

    assert is_content_filter_error(exc) is True


def test_other_provider_codes_are_not_content_filter_errors() -> None:
    exc = _ProviderError(
        "rate limited",
        code="rate_limit_exceeded",
        body={
            "code": "invalid_request_error",
            "error": {"code": "rate_limit_exceeded"},
        },
    )

    assert is_content_filter_error(exc) is False


@pytest.mark.parametrize(
    "message",
    [
        "Error code: content_filter",
        "Blocked by Azure's CONTENT MANAGEMENT POLICY.",
        "{'code': 'ResponsibleAIPolicyViolation'}",
    ],
)
def test_marker_text_identifies_content_filter_error(message: str) -> None:
    assert is_content_filter_error(RuntimeError(message)) is True


@pytest.mark.parametrize(
    "exc",
    [
        RuntimeError("connection reset by peer"),
        _ProviderError("bad request: missing field 'model'"),
    ],
)
def test_plain_errors_are_not_content_filter_errors(exc: BaseException) -> None:
    assert is_content_filter_error(exc) is False


@pytest.mark.parametrize(
    "body",
    [
        "content_filter",
        {"error": "content_filter"},
    ],
)
def test_non_dict_body_values_are_not_inspected(body: Any) -> None:
    exc = _ProviderError("bad request", body=body)

    assert is_content_filter_error(exc) is False


# ---------------------------------------------------------------------------
# content_filter_fallback_model
# ---------------------------------------------------------------------------


def test_light_model_with_different_model_string_is_selected() -> None:
    main = {"provider": "azure_openai", "model_string": "gpt-4o", "temperature": 0.5}
    light = {
        "provider": "azure_openai",
        "model_string": "gpt-4o-mini",
        "temperature": 0.3,
    }

    result = content_filter_fallback_model(main, light)

    assert result == light
    assert result is not light


def test_light_model_with_different_provider_is_selected() -> None:
    main = {"provider": "azure_openai", "model_string": "gpt-4o", "temperature": 0.5}
    light = {"provider": "openai", "model_string": "gpt-4o", "temperature": 0.1}

    result = content_filter_fallback_model(main, light)

    assert result == light


def test_light_model_is_selected_before_gemini_fallback() -> None:
    main = {"provider": "openai", "model_string": "gpt-4o", "temperature": 0.5}
    light = {"provider": "anthropic", "model_string": "claude-haiku-4-5"}

    result = content_filter_fallback_model(main, light)

    assert result == light


def test_light_model_is_selected_for_non_openai_main() -> None:
    main = {"provider": "google_genai", "model_string": "gemini-3-flash-preview"}
    light = {"provider": "anthropic", "model_string": "claude-haiku-4-5"}

    result = content_filter_fallback_model(main, light)

    assert result == light


@pytest.mark.parametrize("main", [None, {}])
def test_light_model_is_selected_when_main_is_missing(
    main: dict[str, Any] | None,
) -> None:
    light = {"provider": "google_genai", "model_string": "gemini-light"}

    result = content_filter_fallback_model(main, light)

    assert result == light


@pytest.mark.parametrize("provider", ["azure_openai", "openai"])
def test_light_model_matching_main_uses_gemini_fallback(provider: str) -> None:
    main = {"provider": provider, "model_string": "gpt-4o", "temperature": 0.4}
    light = {"provider": provider, "model_string": "gpt-4o", "temperature": 0.1}

    result = content_filter_fallback_model(main, light)

    assert result == _gemini_fallback(temperature=0.4)


@pytest.mark.parametrize(
    "light",
    [
        None,
        {},
        {"provider": "openai"},
        {"provider": "openai", "model_string": ""},
    ],
)
def test_light_model_without_model_string_is_ignored(
    light: dict[str, Any] | None,
) -> None:
    main = {"provider": "azure_openai", "model_string": "gpt-4o"}

    result = content_filter_fallback_model(main, light)

    assert result == _gemini_fallback()


@pytest.mark.parametrize(
    "provider", ["azure_openai", "openai", "Azure_OpenAI", "OPENAI"]
)
def test_openai_family_main_uses_configured_gemini_model(provider: str) -> None:
    main = {"provider": provider, "model_string": "gpt-4o"}

    result = content_filter_fallback_model(main)

    assert result == {
        "provider": "google_genai",
        "model_string": GEMINI_LIGHT_MODEL,
        "temperature": 0.2,
    }


@pytest.mark.parametrize(
    ("extras", "expected_temperature"),
    [
        ({}, 0.2),
        ({"temperature": None}, 0.2),
        ({"temperature": 0.7}, 0.7),
        ({"temperature": "0.6"}, 0.6),
    ],
)
def test_gemini_fallback_temperature_comes_from_main_or_default(
    extras: dict[str, Any], expected_temperature: float
) -> None:
    main = {"provider": "azure_openai", "model_string": "gpt-4o", **extras}

    result = content_filter_fallback_model(main)

    assert result == _gemini_fallback(temperature=expected_temperature)


@pytest.mark.parametrize(
    "main",
    [
        {"provider": "google_genai", "model_string": "gemini-3-flash-preview"},
        {"provider": "anthropic", "model_string": "claude-sonnet-4-5"},
        {"provider": "mistral", "model_string": "mistral-large"},
        {"provider": "", "model_string": "gpt-4o"},
        {"model_string": "gpt-4o"},
        {},
        None,
    ],
)
def test_non_openai_main_without_distinct_light_returns_none(
    main: dict[str, Any] | None,
) -> None:
    assert content_filter_fallback_model(main) is None


def test_light_model_matching_non_openai_main_returns_none() -> None:
    main = {"provider": "google_genai", "model_string": "gemini-3-flash-preview"}
    light = {"provider": "google_genai", "model_string": "gemini-3-flash-preview"}

    assert content_filter_fallback_model(main, light) is None
