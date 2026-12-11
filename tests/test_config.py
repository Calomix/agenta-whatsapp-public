from agenta_whatsapp.config import settings


def test_settings_defaults() -> None:
    assert settings.llm_model == "gpt-6-luna"
    assert settings.app_env
