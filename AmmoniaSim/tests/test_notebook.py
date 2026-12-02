"""The exploration notebook must stay agent-safe: valid JSON and no access to the answer key (ADR 0005)."""
import json
from pathlib import Path

NB = Path(__file__).parent.parent / "notebooks" / "explore.ipynb"


def test_notebook_never_reads_answer_key():
    nb = json.loads(NB.read_text())
    source = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    assert "answer_key" not in source and '"key"' not in source and "key/" not in source
    assert "read_parquet" in source       # sanity: the cells were actually found
