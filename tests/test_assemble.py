"""Verification tests for the GEOMETOR Ceva auditable folio pipeline."""

from __future__ import annotations

import re
from pathlib import Path

from geometor.ceva.assemble import (
    PROVENANCE_BEGIN,
    PROVENANCE_END,
    assemble_edition,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_ceva_structure_audit_and_dry_run_assembly() -> None:
    """Verify 126-scan structure map, 102 content folios, 101 graphics, and 71 units."""
    report = assemble_edition(PROJECT_ROOT, write=False)
    audit = report["audit"]

    assert audit["has_structure_map"] is True
    assert audit["total_scans"] == 126
    assert audit["content_folios"] == 102
    assert audit["non_content_folios"] == 24
    assert audit["unmapped_scans"] == []
    assert audit["missing_scans"] == []
    assert audit["missing_rst"] == []
    assert audit["missing_notes"] == []
    assert audit["total_graphics"] == 101
    assert audit["missing_crops"] == []
    assert audit["missing_svgs"] == []
    assert audit["ok"] is True

    assert len(report["units"]) == 71


def test_ceva_compiled_tracks_purity_and_provenance() -> None:
    """Verify zero split words, pure historical tracks, and GitHub provenance tables."""
    book_dir = PROJECT_ROOT / "docsrc" / "de_lineis_rectis"
    assert (book_dir / "summary.rst").is_file()

    report = assemble_edition(PROJECT_ROOT, write=False)
    split_word_re = re.compile(r"[A-Za-zÀ-ÿ]-\s*\n+\s*\.\.\s+folio::")

    for unit in report["units"]:
        unit_dir = PROJECT_ROOT / "docsrc" / unit["unit_id"]
        for fname in ("index.rst", "la.rst"):
            txt = (unit_dir / fname).read_text(encoding="utf-8")
            assert not split_word_re.search(txt), f"Split word across folio break in {unit['unit_id']}/{fname}"
            assert ".. py_file::" not in txt

        notes_txt = (unit_dir / "notes.rst").read_text(encoding="utf-8")
        assert PROVENANCE_BEGIN in notes_txt and PROVENANCE_END in notes_txt
        assert "Primary-Source Folio Traceability" in notes_txt
