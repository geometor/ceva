"""Auditable folio-to-codex assembly pipeline for GEOMETOR Ceva.

Compiles the 102 visually verified 1678 Latin folio transcriptions under
``resources/de_lineis_rectis/folios/`` into the 71 Book Codex leaves under
``docsrc/de_lineis_rectis/``, synchronizes archival copperplate crops and
calibrated ``.euclid-graphic`` SVGs, and injects live GitHub scholar-audit
provenance tables into every leaf's ``notes.rst``.

Usage::

    python -m geometor.ceva.assemble --check
    python -m geometor.ceva.assemble
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

try:
    from photon_platform.publish.folio_assemble import (
        FolioRecord,
        assemble_unit_folios,
        audit_edition_structure,
        load_structure_map,
        migrate_inline_folios_to_frontmatter,
        parse_folio_rst,
        render_provenance_table,
        strip_superseded_png_pictures,
        sync_unit_graphics,
    )
except ModuleNotFoundError:  # Fallback to sibling photon-platform/publish checkout in monorepo
    _publish_src = Path(__file__).resolve().parents[5] / "photon-platform" / "publish" / "src"
    if _publish_src.is_dir() and str(_publish_src) not in sys.path:
        sys.path.insert(0, str(_publish_src))
    from photon_platform.publish.folio_assemble import (
        FolioRecord,
        assemble_unit_folios,
        audit_edition_structure,
        load_structure_map,
        migrate_inline_folios_to_frontmatter,
        parse_folio_rst,
        render_provenance_table,
        strip_superseded_png_pictures,
        sync_unit_graphics,
    )

EDITION_SLUG = "de_lineis_rectis"
PROVENANCE_BEGIN = ".. BEGIN_FOLIO_PROVENANCE"
PROVENANCE_END = ".. END_FOLIO_PROVENANCE"
_UNIT_BREAK_RE = re.compile(r"^\.\.\s+unit-break::\s*(\S+)\s*$")
_FN_DEF_RE = re.compile(r"^\.\.\s+\[(#[^\]]+)\]")


def default_repo_root() -> Path:
    """Return the root directory of the ``geometor/ceva`` repository."""
    return Path(__file__).resolve().parents[3]


def _split_folio_on_unit_breaks(rec: FolioRecord) -> list[tuple[str, FolioRecord]]:
    """Split a multi-unit folio on ``.. unit-break:: <unit_id>`` markers, routing graphics & footnotes."""
    current_unit = rec.unit
    segments: list[tuple[str, list[str]]] = []
    buf: list[str] = []

    for blk in rec.body_blocks:
        m = _UNIT_BREAK_RE.match(blk.strip())
        if m:
            if buf or current_unit:
                segments.append((current_unit, buf))
            current_unit = m.group(1).strip()
            buf = []
        else:
            buf.append(blk)
    segments.append((current_unit, buf))

    if len(segments) == 1:
        return [(segments[0][0], rec)]

    out: list[tuple[str, FolioRecord]] = []
    for seg_unit, seg_blocks in segments:
        if not seg_unit or not seg_blocks:
            continue
        seg_text = "\n\n".join(seg_blocks)
        seg_graphics = [
            g for g in rec.graphics
            if g.file in seg_text or (g.svg_file and g.svg_file in seg_text)
        ]
        seg_footnotes: list[str] = []
        for fn in rec.footnote_blocks:
            m_fn = _FN_DEF_RE.match(fn.strip())
            if m_fn and f"[{m_fn.group(1)}]_" in seg_text:
                seg_footnotes.append(fn)
        seg_rec = FolioRecord(
            folio_id=rec.folio_id,
            rst_path=rec.rst_path,
            png_path=rec.png_path,
            notes_path=rec.notes_path,
            json_path=rec.json_path,
            page=rec.page,
            book=rec.book,
            section=rec.section,
            title=rec.title,
            language=rec.language,
            status=rec.status,
            unit=seg_unit,
            kind=rec.kind,
            signature=rec.signature,
            frontmatter=rec.frontmatter,
            body_blocks=seg_blocks,
            footnote_blocks=seg_footnotes,
            graphics=seg_graphics,
        )
        out.append((seg_unit, seg_rec))
    return out


def collect_edition_folios(repo_root: Path) -> dict[str, list[FolioRecord]]:
    """Load all 102 transcribed content folios and group them by canonical unit ID."""
    edition_dir = repo_root / "resources" / EDITION_SLUG
    smap = load_structure_map(edition_dir)
    mapped = smap.get("folios", {}) if isinstance(smap, dict) else {}
    fdir = edition_dir / "folios"

    grouped: dict[str, list[FolioRecord]] = {}
    for rst_path in sorted(fdir.glob("[0-9][0-9][0-9][0-9].rst")):
        if rst_path.name.endswith(".notes.rst"):
            continue
        fid = rst_path.stem
        rec = parse_folio_rst(rst_path, structure_entry=mapped.get(fid))
        for seg_unit, seg_rec in _split_folio_on_unit_breaks(rec):
            if seg_unit:
                grouped.setdefault(seg_unit, []).append(seg_rec)
    return grouped


def discover_atomic_leaves(repo_root: Path) -> list[str]:
    """Return ordered list of all 71 atomic leaf unit IDs under ``docsrc/de_lineis_rectis/``."""
    doc_ed = repo_root / "docsrc" / EDITION_SLUG
    sections = ("statica_prolegomena", "liber_primus", "liber_secundus", "appendix_geometrica")
    leaves: list[str] = []
    for sec in sections:
        sec_dir = doc_ed / sec
        if not sec_dir.is_dir():
            continue
        leaf_entries: list[tuple[int, str]] = []
        for sub in sorted(p for p in sec_dir.iterdir() if p.is_dir()):
            idx_path = sub / "index.rst"
            if not idx_path.is_file():
                continue
            m_ord = re.search(r"(?m)^:order:\s*(\d+)", idx_path.read_text(encoding="utf-8"))
            order_num = int(m_ord.group(1)) if m_ord else 999
            leaf_entries.append((order_num, f"{EDITION_SLUG}/{sec}/{sub.name}"))
        for _ord, uid in sorted(leaf_entries):
            leaves.append(uid)
    return leaves


def _extract_existing_leaf_header(la_path: Path) -> tuple[list[str], list[str], str]:
    """Read existing top metadata lines, ALL Sphinx anchors, and level-1 heading from ``la.rst``."""
    txt = la_path.read_text(encoding="utf-8")
    meta_lines: list[str] = []
    for line in txt.splitlines():
        if not line.strip():
            break
        if line.startswith(":"):
            meta_lines.append(line)
    anchors = re.findall(r"(?m)^\.\.\s+_([^:]+):", txt)
    m_head = re.search(r"(?m)^([^\n]+)\n={3,}$", txt)
    heading = m_head.group(1).strip() if m_head else la_path.parent.name
    return meta_lines, anchors, heading


def inject_provenance_into_notes(
    notes_path: Path,
    folios: list[FolioRecord],
    *,
    repo_root: Path,
    unit_rel_docsrc: str,
    write: bool = True,
) -> str:
    """Insert or refresh the GitHub scholar-audit provenance table in ``notes_path``."""
    table_rst = render_provenance_table(
        folios,
        repo_root=repo_root,
        gh_org="geometor",
        gh_repo="ceva",
        gh_branch="main",
        unit_rel_docsrc=unit_rel_docsrc,
    ).strip()
    block = f"{PROVENANCE_BEGIN}\n\n{table_rst}\n\n{PROVENANCE_END}\n"
    existing = notes_path.read_text(encoding="utf-8") if notes_path.is_file() else ""
    if PROVENANCE_BEGIN in existing and PROVENANCE_END in existing:
        pattern = re.compile(
            re.escape(PROVENANCE_BEGIN) + r".*?" + re.escape(PROVENANCE_END) + r"\n?",
            re.DOTALL,
        )
        updated = pattern.sub(block, existing, count=1)
    else:
        sep = "\n\n----\n\n" if existing.strip() else ""
        updated = existing.rstrip() + sep + block
    if write:
        notes_path.write_text(updated, encoding="utf-8")
    return updated


def _ensure_archival_plate_class(rst_text: str, inverted_files: set[str]) -> str:
    """Add ``:class: archival-plate`` onto curated inverted ``.. picture::`` directives."""
    if not inverted_files:
        return rst_text
    lines = rst_text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(\s*)\.\.\s+picture::\s+(\S+)\s*$", line)
        if m and Path(m.group(2)).name in inverted_files:
            indent = m.group(1)
            opt_indent = indent + "   "
            out.append(line)
            i += 1
            opts: list[str] = []
            while i < len(lines) and (lines[i].startswith(opt_indent) and lines[i].strip().startswith(":")):
                opts.append(lines[i])
                i += 1
            has_class = any(o.strip().startswith(":class:") for o in opts)
            if not has_class:
                opts.append(f"{opt_indent}:class: archival-plate")
            elif not any("archival-plate" in o for o in opts if o.strip().startswith(":class:")):
                opts = [
                    f"{o} archival-plate" if o.strip().startswith(":class:") else o
                    for o in opts
                ]
            out.extend(opts)
            continue
        out.append(line)
        i += 1
    return "\n".join(out) + ("\n" if rst_text.endswith("\n") else "")


def _upsert_folio_meta(meta_lines: list[str], folio_ids: list[str]) -> list[str]:
    """Ensure ``:folio:`` and ``:folios:`` are present and up to date in leaf metadata."""
    deduped = list(dict.fromkeys(folio_ids))
    if not deduped:
        return meta_lines
    cleaned = [
        ln for ln in meta_lines
        if not ln.startswith(":folio:") and not ln.startswith(":folios:")
    ]
    cleaned.append(f":folio: {deduped[0]}")
    cleaned.append(f":folios: {', '.join(deduped)}")
    return cleaned


def assemble_edition(
    repo_root: Path | None = None,
    *,
    write: bool = True,
    write_la: bool = True,
) -> dict[str, Any]:
    """Audit and compile all 71 atomic leaves of *De lineis rectis* (1678)."""
    root = (repo_root or default_repo_root()).resolve()
    edition_dir = root / "resources" / EDITION_SLUG
    book_dir = root / "docsrc" / EDITION_SLUG
    audit = audit_edition_structure(edition_dir)
    grouped = collect_edition_folios(root)
    leaves = discover_atomic_leaves(root)

    # Collect all plate-sheet diagram graphics and all curated inverted artworks
    all_plate_records: list[FolioRecord] = grouped.get(
        f"{EDITION_SLUG}/appendix_geometrica/tabulae", []
    )
    inverted_art_files: set[str] = set()
    for recs in grouped.values():
        for rec in recs:
            for gfx in rec.graphics:
                if gfx.publish_png and gfx.invert_png:
                    inverted_art_files.add(gfx.file)

    units_report: list[dict[str, Any]] = []
    for unit_id in leaves:
        unit_dir = root / "docsrc" / unit_id
        la_path = unit_dir / "la.rst"
        en_path = unit_dir / "index.rst"
        notes_path = unit_dir / "notes.rst"
        folios = grouped.get(unit_id, [])
        if not folios:
            raise ValueError(f"No transcribed folios found for unit {unit_id}")

        is_tabulae = unit_id == f"{EDITION_SLUG}/appendix_geometrica/tabulae"
        folio_ids = [r.folio_id for r in folios]

        # Keep tabulae gallery la.rst (which documents all 10 folding sheets + blank versos 0103..0126)
        if write_la and not is_tabulae:
            meta_lines, anchors, heading = _extract_existing_leaf_header(la_path)
            meta_lines = _upsert_folio_meta(meta_lines, folio_ids)
            compiled = assemble_unit_folios(
                folios,
                edition_slug="",
                heading=heading,
                canonical_id="",
                order=None,
                track_type="la",
                rst_class="latin-source",
                anchor="",
                skip_leading_headings=False,
            )
            # Strip superseded diagram PNGs sourced from folding Tabulae sheets
            compiled = strip_superseded_png_pictures(compiled, [*folios, *all_plate_records])
            compiled = _ensure_archival_plate_class(compiled, inverted_art_files)
            # Replace generated header block with preserved leaf metadata + anchors
            body_start = compiled.find(f"{heading}\n{'=' * max(3, len(heading))}")
            body_rest = compiled[body_start:] if body_start != -1 else compiled
            header_parts = ["\n".join(meta_lines)]
            if anchors:
                header_parts.append("\n".join(f".. _{a}:" for a in anchors))
            header_parts.append(body_rest)
            final_la = "\n\n".join(header_parts)
            if write:
                la_path.write_text(final_la, encoding="utf-8")

        if write:
            if is_tabulae:
                # Sync ONLY the 10 full-sheet g0 copperplates (inverted) into tabulae/
                g0_records = [
                    FolioRecord(
                        folio_id=r.folio_id,
                        rst_path=r.rst_path,
                        png_path=r.png_path,
                        notes_path=r.notes_path,
                        json_path=r.json_path,
                        page=r.page,
                        book=r.book,
                        section=r.section,
                        title=r.title,
                        language=r.language,
                        status=r.status,
                        unit=r.unit,
                        kind=r.kind,
                        signature=r.signature,
                        frontmatter=r.frontmatter,
                        body_blocks=r.body_blocks,
                        footnote_blocks=r.footnote_blocks,
                        graphics=[g for g in r.graphics if g.id == "g0"],
                    )
                    for r in folios
                ]
                sync_unit_graphics(
                    g0_records,
                    unit_dir,
                    invert_art_pngs=True,
                    prune_superseded_pngs=True,
                )
                for tab_name in ("index.rst", "la.rst"):
                    tab_path = unit_dir / tab_name
                    if tab_path.is_file():
                        txt = tab_path.read_text(encoding="utf-8")
                        txt = _ensure_archival_plate_class(txt, inverted_art_files)
                        txt = migrate_inline_folios_to_frontmatter(txt)
                        tab_path.write_text(txt, encoding="utf-8")
            else:
                sync_unit_graphics(
                    folios,
                    unit_dir,
                    invert_art_pngs=True,
                    prune_superseded_pngs=True,
                )
                # Prune any superseded proposition diagram PNGs (01XX.g[1-9]*.png) whose sibling .svg exists
                for png_path in sorted(unit_dir.glob("*.g*.png")):
                    if png_path.name not in inverted_art_files and png_path.with_suffix(".svg").is_file():
                        png_path.unlink()
                if en_path.is_file():
                    en_txt = en_path.read_text(encoding="utf-8")
                    en_txt = strip_superseded_png_pictures(en_txt, [*folios, *all_plate_records])
                    en_txt = _ensure_archival_plate_class(en_txt, inverted_art_files)
                    en_txt = migrate_inline_folios_to_frontmatter(
                        en_txt,
                        explicit_folios=folio_ids,
                    )
                    en_path.write_text(en_txt, encoding="utf-8")

            for aux_name in ("summary.rst", "notes.rst"):
                aux_path = unit_dir / aux_name
                if aux_path.is_file():
                    aux_txt = aux_path.read_text(encoding="utf-8")
                    aux_txt = migrate_inline_folios_to_frontmatter(aux_txt)
                    aux_path.write_text(aux_txt, encoding="utf-8")

        inject_provenance_into_notes(
            notes_path,
            folios,
            repo_root=root,
            unit_rel_docsrc=unit_id,
            write=write,
        )
        units_report.append(
            {
                "unit_id": unit_id,
                "folios": folio_ids,
            }
        )

    if write:
        for extra_rst in sorted(book_dir.rglob("*.rst")):
            txt = extra_rst.read_text(encoding="utf-8")
            if ".. folio::" in txt:
                migrated = migrate_inline_folios_to_frontmatter(txt)
                extra_rst.write_text(migrated, encoding="utf-8")

    return {"edition": EDITION_SLUG, "audit": audit, "units": units_report}


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for the GEOMETOR Ceva folio-to-codex assembler."""
    parser = argparse.ArgumentParser(description="GEOMETOR Ceva auditable folio-to-codex assembler")
    parser.add_argument("--repo", type=Path, default=default_repo_root(), help="Path to ceva repository root")
    parser.add_argument("--check", action="store_true", help="Dry-run audit and assembly without writing files")
    parser.add_argument("--notes-only", action="store_true", help="Refresh provenance tables only without rewriting la.rst")
    args = parser.parse_args(argv)

    report = assemble_edition(args.repo, write=not args.check, write_la=not args.notes_only)
    audit = report["audit"]
    mode = "DRY-RUN" if args.check else "ASSEMBLED"
    print(
        f"[{mode}] {report['edition']}: {audit['content_folios']}/{audit['total_scans']} content folios, "
        f"graphics={audit['total_graphics']}, audit_ok={audit['ok']}"
    )
    for unit in report["units"]:
        print(f"  - {unit['unit_id']} ({','.join(unit['folios'])})")
    return 0 if audit["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
