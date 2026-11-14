"""Tests for native-terminal attach routing."""
import subprocess

from armada_ai.infrastructure import terminal_attach


def _completed(cmd, returncode=0):
    return subprocess.CompletedProcess(
        args=cmd, returncode=returncode, stdout="", stderr="",
    )


def _setup(monkeypatch, system="Darwin", has_iterm=True):
    monkeypatch.setattr(terminal_attach.tmux_session, "has_tmux", lambda: True)
    monkeypatch.setattr(
        terminal_attach.tmux_session, "cleanup_stale_sessions", lambda: None,
    )
    monkeypatch.setattr(
        terminal_attach.tmux_session,
        "agent_session",
        lambda name: f"armada-{name}",
    )
    monkeypatch.setattr(terminal_attach.platform, "system", lambda: system)
    monkeypatch.setattr(
        terminal_attach.os.path,
        "exists",
        lambda path: has_iterm and "iTerm" in path,
    )


def _record_runs(monkeypatch, calls):
    def run(cmd, *args, **kwargs):
        calls.append(cmd)
        return _completed(cmd)

    monkeypatch.setattr(terminal_attach.subprocess, "run", run)


class TestAttachToNode:
    def test_prefers_new_terminal_over_switch_client(self, monkeypatch):
        """A server started inside tmux must not hijack the client."""
        _setup(monkeypatch)
        monkeypatch.setenv("TMUX", "/private/tmp/tmux-501/default,1,0")
        monkeypatch.setattr(terminal_attach, "_try_iterm_attach", lambda *a, **k: None)
        calls = []
        _record_runs(monkeypatch, calls)

        assert terminal_attach.attach_to_node("alpha") is None
        assert not any("switch-client" in cmd for cmd in calls)

    def test_falls_back_to_switch_client(self, monkeypatch):
        """An interactive caller inside tmux can switch clients as a fallback."""
        _setup(monkeypatch)
        monkeypatch.setattr(terminal_attach, "_can_switch_client", lambda: True)
        monkeypatch.setattr(terminal_attach, "_try_iterm_attach", lambda *a, **k: "no")
        monkeypatch.setattr(
            terminal_attach, "_try_terminal_attach", lambda *a, **k: "no",
        )
        calls = []
        _record_runs(monkeypatch, calls)

        assert terminal_attach.attach_to_node("alpha") is None
        assert any("switch-client" in cmd for cmd in calls)

    def test_server_without_tty_does_not_switch(self, monkeypatch):
        """The daemon inherits TMUX but must not hijack a client."""
        _setup(monkeypatch)
        monkeypatch.setenv("TMUX", "/private/tmp/tmux-501/default,1,0")
        monkeypatch.setattr(terminal_attach, "_can_switch_client", lambda: False)
        monkeypatch.setattr(terminal_attach, "_try_iterm_attach", lambda *a, **k: "no")
        monkeypatch.setattr(
            terminal_attach, "_try_terminal_attach", lambda *a, **k: "no",
        )
        calls = []
        _record_runs(monkeypatch, calls)

        result = terminal_attach.attach_to_node("alpha")
        assert result and "Cannot auto-open terminal" in result
        assert not any("switch-client" in cmd for cmd in calls)

    def test_no_terminal_and_no_tmux_returns_error(self, monkeypatch):
        _setup(monkeypatch)
        monkeypatch.delenv("TMUX", raising=False)
        monkeypatch.setattr(terminal_attach, "_try_iterm_attach", lambda *a, **k: "no")
        monkeypatch.setattr(
            terminal_attach, "_try_terminal_attach", lambda *a, **k: "no",
        )
        calls = []
        _record_runs(monkeypatch, calls)

        result = terminal_attach.attach_to_node("alpha")
        assert result and "Cannot auto-open terminal" in result
        assert not any("switch-client" in cmd for cmd in calls)

    def test_linux_opens_a_terminal(self, monkeypatch):
        _setup(monkeypatch, system="Linux")
        monkeypatch.setenv("TMUX", "/private/tmp/tmux-501/default,1,0")
        monkeypatch.setattr(terminal_attach, "_try_linux_attach", lambda *a, **k: None)
        calls = []
        _record_runs(monkeypatch, calls)

        assert terminal_attach.attach_to_node("alpha") is None
        assert not any("switch-client" in cmd for cmd in calls)
