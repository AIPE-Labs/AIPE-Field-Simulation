"""The self-test passes without Elmer, and the recorded runs shipped in the package are the ones in results/."""
import json
from pathlib import Path

from aipe_fieldsim import cli
from aipe_fieldsim.selftest import run_self_test

REPO = Path(__file__).resolve().parents[1]
PACKAGED = REPO / "src" / "aipe_fieldsim" / "recorded"


def test_packaged_recorded_runs_are_byte_identical_to_results():
    sums = json.loads((PACKAGED / "SHA256SUMS.json").read_text())
    assert len(sums) == 8
    for name in sums:
        assert (PACKAGED / name).read_bytes() == (REPO / "results" / name[:-5] / "summary.json").read_bytes(), name


def test_self_test_passes_and_writes_nothing_here(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", "")  # no ElmerSolver, whatever this machine has
    for var in ("AIPE_ELMERSOLVER", "AIPE_ELMERGRID", "ELMER_HOME", "AIPE_WORKSPACE_ROOT"):
        monkeypatch.delenv(var, raising=False)
    assert cli.main(["self-test"]) == 0
    out = capsys.readouterr().out
    assert "does NOT show that a finite-element solve works" in out and "FAIL" not in out
    assert list(tmp_path.iterdir()) == []


def test_self_test_fails_on_a_changed_recorded_value(monkeypatch):
    import aipe_fieldsim.selftest as st

    original = st._load

    def tampered(name):
        data, raw = original(name)
        if name == "coax_magnetostatic.json":
            data["comparisons"][0]["rel_error_finest"] = 0.5
        return data, raw

    monkeypatch.setattr(st, "_load", tampered)
    lines = []
    assert st.run_self_test(echo=lines.append) == 1
    assert any(line.startswith("  FAIL coax_magnetostatic") for line in lines)
