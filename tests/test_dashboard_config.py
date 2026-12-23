"""Tests for dashboard configuration defaults."""

from core.config import ConfigurationManager, Environment


def test_dashboard_disabled_by_default_in_development(monkeypatch, tmp_path):
    """Dashboard should default to disabled in development when not configured."""
    monkeypatch.delenv("DASHBOARD__ENABLED", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.chdir(tmp_path)

    config_manager = ConfigurationManager(base_path=tmp_path)
    config = config_manager.load_config(env=Environment.DEVELOPMENT)

    assert config.dashboard.enabled is False


def test_dashboard_respects_explicit_enable(monkeypatch, tmp_path):
    """Explicitly enabling the dashboard should be honored."""
    monkeypatch.setenv("DASHBOARD__ENABLED", "true")
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.chdir(tmp_path)

    config_manager = ConfigurationManager(base_path=tmp_path)
    config = config_manager.load_config(env=Environment.DEVELOPMENT)

    assert config.dashboard.enabled is True


def test_dashboard_listens_only_on_this_machine_by_default(monkeypatch, tmp_path):
    """It shows the logs without a password, so others must not reach it."""
    monkeypatch.setenv("DASHBOARD__ENABLED", "true")
    monkeypatch.delenv("DASHBOARD__HOST", raising=False)
    monkeypatch.chdir(tmp_path)

    config = ConfigurationManager(base_path=tmp_path).load_config(
        env=Environment.DEVELOPMENT
    )

    assert config.dashboard.host == "127.0.0.1"


def test_dashboard_can_be_opened_to_other_machines(monkeypatch, tmp_path):
    """Another address is a choice that the user makes."""
    monkeypatch.setenv("DASHBOARD__HOST", "192.0.2.10")
    monkeypatch.chdir(tmp_path)

    config = ConfigurationManager(base_path=tmp_path).load_config(
        env=Environment.DEVELOPMENT
    )

    assert config.dashboard.host == "192.0.2.10"
