"""Verification tests for the GEOMETOR Ceva auditable folio pipeline."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from geometor.ceva.assemble import (
    EDITION_SLUG,
    PROVENANCE_BEGIN,
    PROVENANCE_END,
    assemble_edition,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_ceva_structure_audit_and_dry_run_assembly() -> None:
    """Verify 126-scan structure map, 102 content folios, 101 graphics, 71 units, and zero drift."""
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
    assert report["diffs"] == []
    assert report["ok"] is True


def test_ceva_compiled_tracks_purity_and_provenance() -> None:
    """Verify zero split words, pure historical tracks, zero-table colophons, and clean sources."""
    book_dir = PROJECT_ROOT / "docsrc" / EDITION_SLUG
    assert (book_dir / "summary.rst").is_file()

    # Pre-existing hygiene: no generated _stats.rst.inc under docsrc/sources/
    sources_dir = PROJECT_ROOT / "docsrc" / "sources"
    assert not (sources_dir / "_stats.rst.inc").exists()
    assert "_stats.rst.inc" not in (sources_dir / "index.rst").read_text(encoding="utf-8")

    report = assemble_edition(PROJECT_ROOT, write=False)
    split_word_re = re.compile(r"[A-Za-zÀ-ÿ]-\s*\n+\s*\.\.\s+folio::")

    for unit in report["units"]:
        unit_dir = PROJECT_ROOT / "docsrc" / unit["unit_id"]
        for fname in ("index.rst", "la.rst"):
            txt = (unit_dir / fname).read_text(encoding="utf-8")
            assert not split_word_re.search(txt), (
                f"Split word across folio break in {unit['unit_id']}/{fname}"
            )
            assert ".. py_file::" not in txt

        notes_txt = (unit_dir / "notes.rst").read_text(encoding="utf-8")
        assert PROVENANCE_BEGIN in notes_txt and PROVENANCE_END in notes_txt
        assert ".. container:: provenance-colophon" in notes_txt
        assert "**Archival Provenance:**" in notes_txt
        assert "Primary-Source Folio Traceability" not in notes_txt


def test_ceva_assembler_detects_title_drift(tmp_path: Path) -> None:
    """Verify zero-docsrc assembly from resources alone and drift detection on mutated docsrc."""
    src_ed = PROJECT_ROOT / "resources" / EDITION_SLUG
    dst_ed = tmp_path / "resources" / EDITION_SLUG
    dst_folios = dst_ed / "folios"
    dst_folios.mkdir(parents=True)
    shutil.copy2(src_ed / "structure_map.json", dst_ed / "structure_map.json")
    for sub in ("en", "la", "summary", "notes", "apparatus"):
        if (src_ed / sub).is_dir():
            shutil.copytree(src_ed / sub, dst_ed / sub)
    for fpath in (src_ed / "folios").iterdir():
        if fpath.suffix in {".rst", ".json", ".svg"}:
            shutil.copy2(fpath, dst_folios / fpath.name)
        elif fpath.suffix == ".png":
            (dst_folios / fpath.name).symlink_to(fpath)

    assert not (tmp_path / "docsrc").exists()
    built = assemble_edition(tmp_path, write=True)
    assert built["ok"] is True

    clean = assemble_edition(tmp_path, write=False)
    assert clean["ok"] is True
    assert clean["diffs"] == []

    target = tmp_path / "docsrc" / EDITION_SLUG / "liber_primus" / "prop_02" / "index.rst"
    stale_txt = target.read_text(encoding="utf-8").replace(
        "Proposition II\n==============",
        "Proposition II: Invented Modern Subtitle\n=======================================",
    )
    target.write_text(stale_txt, encoding="utf-8")

    dirty = assemble_edition(tmp_path, write=False)
    assert dirty["ok"] is False
    assert dirty["diffs"] != []
    assert dirty["ok"] is False
    assert "liber_primus/prop_02/index.rst" in dirty["diffs"]
