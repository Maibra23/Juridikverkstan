"""Tester för utils.llm.

Täcker tokenupplösning, modellkedjan och routningen till DeepInfra,
<think>-strippning, prompt-hashning, sessionstak (nya hashar debiteras,
cacheträffar inte) och felhierarkin
LLMUnavailableError/LLMSessionCapError/LLMDailyCapError. Undviker riktiga
nätverksanrop; InferenceClient ersätts med en fejk.
"""

from __future__ import annotations

import pytest

from utils.llm import (
    DEFAULT_MODEL,
    DEFAULT_PROVIDER,
    FALLBACK_MODEL,
    ROUTES,
    SESSION_CALL_CAP,
    LLMUnavailableError,
    _strip_think_tags,
    get_active_model,
    get_hf_token,
    get_llm_config,
    is_llm_available,
    routed_model,
    verify_lagrum,
)

# --- Token och konfiguration ------------------------------------------------

def test_get_hf_token_from_env(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf_test_value")
    assert get_hf_token() == "hf_test_value"


def test_get_hf_token_missing(monkeypatch):
    monkeypatch.delenv("HF_TOKEN", raising=False)
    assert get_hf_token() is None


def test_is_llm_available_false_when_missing(monkeypatch):
    monkeypatch.delenv("HF_TOKEN", raising=False)
    assert is_llm_available() is False


def test_is_llm_available_true_with_token(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf_test")
    assert is_llm_available() is True


def test_get_llm_config_defaults(monkeypatch):
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    config = get_llm_config()
    assert config.token is None
    assert config.model == DEFAULT_MODEL
    assert config.provider == DEFAULT_PROVIDER


def test_get_llm_config_ignores_old_model_and_provider_settings(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf_x")
    monkeypatch.setenv("LLM_MODEL", "Qwen/Qwen3-8B")
    monkeypatch.setenv("LLM_PROVIDER", "featherless-ai")
    config = get_llm_config()
    assert config.token == "hf_x"
    assert config.model == DEFAULT_MODEL
    assert config.provider == DEFAULT_PROVIDER


# --- Modellkedja och provider -----------------------------------------------

def test_models_and_provider_match_the_other_apps():
    assert DEFAULT_MODEL == "Qwen/Qwen3-14B"
    assert FALLBACK_MODEL == "Qwen/Qwen3-Next-80B-A3B-Instruct"
    assert DEFAULT_PROVIDER == "deepinfra"
    assert ROUTES == (PRIMAR, BACKUP, RESERV)
    assert get_active_model() == DEFAULT_MODEL


def test_routed_model():
    assert routed_model(DEFAULT_MODEL) == "Qwen/Qwen3-14B:deepinfra"
    assert routed_model(FALLBACK_MODEL) == "Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra"
    assert routed_model("Qwen/Qwen3-14B:together") == "Qwen/Qwen3-14B:together"


class _Svar:
    def __init__(self, text: str) -> None:
        message = type("M", (), {"content": text})()
        self.choices = [type("C", (), {"message": message})()]


class _HttpFel(Exception):
    def __init__(self, status: int) -> None:
        super().__init__(f"HTTP {status}")
        self.response = type("R", (), {"status_code": status})()


class _FejkRouter:
    def __init__(self, fel: dict[str, Exception] | None = None) -> None:
        self.fel = fel or {}
        self.modeller: list[str] = []
        self.meddelanden: list[str] = []

    def chat_completion(self, *, messages, model, **_kwargs):
        self.modeller.append(model)
        self.meddelanden.append(messages[-1]["content"])
        if model in self.fel:
            raise self.fel[model]
        return _Svar(f"svar från {model}")


PRIMAR = "Qwen/Qwen3-14B:deepinfra"
BACKUP = "Qwen/Qwen3-14B:nextbit"
RESERV = "Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra"


def _klient(router: _FejkRouter):
    from utils.llm import LLMClient

    klient = LLMClient(token="hf_x")
    klient._client = router
    return klient


def test_client_uses_the_router(monkeypatch):
    import huggingface_hub

    from utils.llm import ROUTER_URL, LLMClient

    installningar: dict = {}

    class _Fangad:
        def __init__(self, **kwargs):
            installningar.update(kwargs)

    monkeypatch.setattr(huggingface_hub, "InferenceClient", _Fangad)
    LLMClient(token="hf_x")
    assert installningar["base_url"] == ROUTER_URL
    assert installningar["api_key"] == "hf_x"


def test_chat_goes_to_the_default_model_first(monkeypatch):
    monkeypatch.delenv("LLM_THINKING", raising=False)
    router = _FejkRouter()
    assert _klient(router).chat("sys", "fråga") == f"svar från {PRIMAR}"
    assert router.modeller == [PRIMAR]


def test_chat_tries_nextbit_when_deepinfra_fails(monkeypatch):
    monkeypatch.delenv("LLM_THINKING", raising=False)
    router = _FejkRouter({PRIMAR: _HttpFel(429)})
    assert _klient(router).chat("sys", "fråga") == f"svar från {BACKUP}"
    assert router.modeller == [PRIMAR, BACKUP]
    assert router.meddelanden[1].endswith("/no_think")


def test_chat_falls_back_when_both_providers_fail(monkeypatch):
    monkeypatch.delenv("LLM_THINKING", raising=False)
    router = _FejkRouter({PRIMAR: _HttpFel(400), BACKUP: _HttpFel(503)})
    assert _klient(router).chat("sys", "fråga") == f"svar från {RESERV}"
    assert router.modeller == [PRIMAR, BACKUP, RESERV]
    # Instruct-reserven tänker aldrig och får ingen /no_think-växel.
    assert router.meddelanden[0].endswith("/no_think")
    assert router.meddelanden[2] == "fråga"


@pytest.mark.parametrize("status", [401, 402, 403])
def test_chat_does_not_fall_back_on_a_token_error(status):
    router = _FejkRouter({PRIMAR: _HttpFel(status)})
    with pytest.raises(LLMUnavailableError):
        _klient(router).chat("sys", "fråga")
    assert router.modeller == [PRIMAR]


def test_chat_raises_when_every_model_fails():
    router = _FejkRouter({PRIMAR: _HttpFel(500), BACKUP: _HttpFel(500), RESERV: _HttpFel(500)})
    with pytest.raises(LLMUnavailableError):
        _klient(router).chat("sys", "fråga")
    assert router.modeller == [PRIMAR, BACKUP, RESERV]


# --- <think>-strippning -----------------------------------------------------

def test_strip_think_tags_removes_block():
    assert _strip_think_tags("<think>funderar</think>Svaret är 36 § AvtL.") == (
        "Svaret är 36 § AvtL."
    )


def test_strip_think_tags_handles_unclosed_block():
    assert _strip_think_tags("Innan<think>avbrutet mitt i") == "Innan"


# --- Felhierarki ------------------------------------------------------------

def test_llm_unavailable_error_is_exception():
    err = LLMUnavailableError("test")
    assert isinstance(err, Exception)
    assert str(err) == "test"


def test_session_call_cap_constant():
    assert SESSION_CALL_CAP == 40


def test_llm_session_cap_error_is_subclass_of_unavailable():
    from utils.llm import LLMSessionCapError

    assert issubclass(LLMSessionCapError, LLMUnavailableError)


def test_llm_daily_cap_error_is_subclass_of_unavailable():
    from utils.llm import LLMDailyCapError

    assert issubclass(LLMDailyCapError, LLMUnavailableError)


def test_session_cap_message_is_user_friendly_swedish():
    from utils.llm import SESSION_CAP_MESSAGE

    assert "förklaringar" in SESSION_CAP_MESSAGE.lower()
    # Får inte lova att omladdning bevarar inmatningar (session state dör).
    assert "Uppdatera sidan" not in SESSION_CAP_MESSAGE
    # Får inte läcka LLM/tutor-abstraktionen till användaren.
    assert "LLM" not in SESSION_CAP_MESSAGE
    assert "tutor" not in SESSION_CAP_MESSAGE.lower()


def test_cached_chat_raises_session_cap_when_used_up(monkeypatch):
    from utils import llm as llm_mod
    from utils.llm import LLMSessionCapError, cached_chat

    monkeypatch.setattr(llm_mod, "get_session_calls_remaining", lambda: 0)
    with pytest.raises(LLMSessionCapError):
        cached_chat("sys", "user")


# --- verify_lagrum delegerar till utils.lagrum ------------------------------

def test_verify_lagrum_delegates_to_lagrum_module():
    (traff,) = verify_lagrum("Se 36 § AvtL.")
    assert traff.status == "VERIFIERAD"
