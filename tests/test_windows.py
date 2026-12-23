"""Tests for the Windows start in UTF-8 mode and the font of the frame labels."""

import sys
from types import SimpleNamespace

from instagram_axi import entry
from instagram_axi.adapters.cutter import label_font


def test_the_label_gets_a_font_file_only_on_windows(monkeypatch):
    monkeypatch.setenv("WINDIR", r"D:\Win")
    assert label_font("win32") == r"fontfile='D\:/Win/Fonts/arial.ttf':"
    assert label_font("linux") == ""


def test_windows_without_utf8_mode_starts_again_in_that_mode(monkeypatch):
    calls = []

    def call(command, env):
        calls.append((command, env))
        return 7

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "flags", SimpleNamespace(utf8_mode=0))
    monkeypatch.setattr(sys, "argv", ["instagram-axi", "post", "FX_Post_001"])
    monkeypatch.setattr(entry.subprocess, "call", call)
    assert entry.main() == 7
    [(command, env)] = calls
    assert command == [sys.executable, "-c", entry.UTF8_START, "post", "FX_Post_001"]
    assert env["PYTHONUTF8"] == "1"
