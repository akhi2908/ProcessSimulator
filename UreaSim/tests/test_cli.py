import pytest

from ureasim.cli import main


def test_help_runs(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--help"])
    assert e.value.code == 0
    assert "generate" in capsys.readouterr().out


def test_describe(tmp_path):
    out = tmp_path / "PD.md"
    main(["describe", "--out", str(out)])
    assert out.read_text().startswith("# Urea synthesis and evaporation")
