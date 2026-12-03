"""The image-size script sums uncompressed layer sizes and enforces the size budget."""

import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("image_size", ROOT / "scripts" / "image_size.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_layer_bytes_sums_every_layer_including_empty_ones() -> None:
    assert _module().layer_bytes("0\n0\n393000000\n156000\n\n133700000\n") == 526856000


def test_human_reports_megabytes_below_a_gigabyte() -> None:
    module = _module()
    assert module.human(526_868_480) == "527 MB"
    assert module.human(1_210_000_000) == "1.21 GB"


@pytest.mark.parametrize(("max_mb", "code"), [(600, 0), (500, 1)])
def test_budget_fails_only_when_the_image_is_larger(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], max_mb: int, code: int
) -> None:
    module = _module()

    def fake_run(cmd: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        assert cmd[:3] == ["docker", "history", "-H=false"]
        return subprocess.CompletedProcess(cmd, 0, stdout="393000000\n133868480\n")

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    monkeypatch.setattr("sys.argv", ["image_size.py", "api:ci", "--max-mb", str(max_mb)])
    assert module.main() == code
    assert "api:ci: 527 MB" in capsys.readouterr().out
