"""Auditable folio-to-codex assembly pipeline for GEOMETOR Ceva.

Compiles the 102 visually verified 1678 Latin folio transcriptions under
``resources/de_lineis_rectis/folios/`` into the 71 Book Codex leaves and
section containers under ``docsrc/de_lineis_rectis/``, enforces primary-source
1678 title parity from ``resources/de_lineis_rectis/structure_map.json``,
synchronizes archival copperplate crops and calibrated ``.euclid-graphic``
SVGs, and injects zero-table archival provenance colophons into every leaf's
``notes.rst``.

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
        render_provenance_colophon,
        strip_superseded_png_pictures,
        sync_collection_containers,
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
        render_provenance_colophon,
        strip_superseded_png_pictures,
        sync_collection_containers,
        sync_unit_graphics,
    )

EDITION_SLUG = "de_lineis_rectis"
PROVENANCE_BEGIN = ".. BEGIN_FOLIO_PROVENANCE"
PROVENANCE_END = ".. END_FOLIO_PROVENANCE"
_UNIT_BREAK_RE = re.compile(r"^\.\.\s+unit-break::\s*(\S+)\s*$")
_FN_DEF_RE = re.compile(r"^\.\.\s+\[(#[^\]]+)\]")
_META_LINE_RE = re.compile(r"^:([a-zA-Z0-9_-]+):(?!`)\s*(.*)$")
_ANCHOR_RE = re.compile(r"^\.\.\s+_([^:]+):\s*$")
_H1_UNDERLINE_RE = re.compile(r"^={3,}\s*$")
_REF_BULLET_RE = re.compile(r"^(\*\s+:ref:`)[^<]+(<([^>]+)>`.*)$")


def default_repo_root() -> Path:
    """Return the root directory of the ``geometor/ceva`` repository."""
    return Path(__file__).resolve().parents[3]


def _rst_h1(title: str) -> str:
    """Return an RST level-1 heading with a matching ``=`` underline."""
    clean = " ".join(title.splitlines()).strip()
    return f"{clean}\n{'=' * max(3, len(clean))}"


def _write_if_changed(
    path: Path,
    content: str,
    *,
    write: bool,
    book_dir: Path,
    diffs: list[str],
    written: list[str],
) -> bool:
    """Write ``content`` to ``path`` when changed, or record drift in ``diffs``."""
    existing = path.read_text(encoding="utf-8") if path.is_file() else None
    if existing == content:
        return False
    try:
        rel = path.resolve().relative_to(book_dir.resolve()).as_posix()
    except ValueError:
        rel = path.name
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        written.append(rel)
    else:
        diffs.append(rel)
    return True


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
            g
            for g in rec.graphics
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


def _split_rst_document(text: str) -> tuple[list[tuple[str, str]], list[str], str, str]:
    """Split an RST track file into ``(meta_pairs, anchors, h1_title, body_after_h1)``."""
    lines = text.splitlines()
    meta: list[tuple[str, str]] = []
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if not stripped:
            idx += 1
            if meta:
                break
            continue
        m = _META_LINE_RE.match(stripped)
        if m:
            meta.append((m.group(1).strip(), m.group(2).strip()))
            idx += 1
            continue
        break

    while idx < len(lines) and not lines[idx].strip():
        idx += 1

    anchors: list[str] = []
    while idx < len(lines):
        stripped = lines[idx].strip()
        if not stripped:
            idx += 1
            continue
        m_anc = _ANCHOR_RE.match(stripped)
        if m_anc:
            anchors.append(m_anc.group(1).strip())
            idx += 1
            continue
        break

    h1 = ""
    if (
        idx + 1 < len(lines)
        and lines[idx].strip()
        and _H1_UNDERLINE_RE.match(lines[idx + 1].strip())
    ):
        h1 = lines[idx].strip()
        idx += 2
        while idx < len(lines) and not lines[idx].strip():
            idx += 1

    body = "\n".join(lines[idx:]).strip()
    return meta, anchors, h1, body


def _upsert_meta_fields(
    meta: list[tuple[str, str]],
    updates: dict[str, str],
    *,
    folio_ids: list[str] | None = None,
    preserve_extra_folios: bool = False,
) -> list[tuple[str, str]]:
    """Update frontmatter fields cleanly while preserving field ordering."""
    existing_map: dict[str, str] = {}
    order: list[str] = []
    for k, v in meta:
        if k not in existing_map:
            order.append(k)
        existing_map[k] = v

    for k, v in updates.items():
        if v:
            if k not in existing_map:
                if k == "title" and "breadcrumb_title" in order:
                    order.insert(order.index("breadcrumb_title"), k)
                elif k == "breadcrumb_title" and "title" in order:
                    order.insert(order.index("title") + 1, k)
                else:
                    order.append(k)
            existing_map[k] = v

    if folio_ids:
        merged_folios = list(dict.fromkeys(folio_ids))
        if preserve_extra_folios and "folios" in existing_map:
            for tok in re.split(r"[\s,]+", existing_map["folios"].strip()):
                if re.fullmatch(r"\d{4}", tok) and tok not in merged_folios:
                    merged_folios.append(tok)
            primary = merged_folios[0]
            merged_folios = [primary, *sorted(f for f in merged_folios if f != primary)]
        existing_map["folio"] = merged_folios[0]
        existing_map["folios"] = ", ".join(merged_folios)
        for fk in ("folio", "folios"):
            if fk not in order:
                order.append(fk)

    return [(k, existing_map[k]) for k in order if existing_map.get(k)]


def _render_rst_document(
    meta: list[tuple[str, str]],
    anchors: list[str],
    heading: str,
    body: str,
) -> str:
    """Render a complete RST track document with frontmatter, anchors, H1, and body."""
    parts: list[str] = []
    if meta:
        parts.append("\n".join(f":{k}: {v}" for k, v in meta))
    if anchors:
        parts.append("\n".join(f".. _{a}:" for a in anchors))
    parts.append(_rst_h1(heading))
    if body.strip():
        parts.append(body.strip())
    return "\n\n".join(parts) + "\n"


def _upsert_leading_rubric(body: str, rubric_text: str) -> str:
    """Insert or refresh a leading ``.. rubric::`` directive directly under the H1."""
    if not rubric_text.strip():
        return body.strip()
    rubric_line = f".. rubric:: {rubric_text.strip()}"
    stripped = body.lstrip()
    if stripped.startswith(".. rubric::"):
        lines = stripped.splitlines()
        lines[0] = rubric_line
        return "\n".join(lines).strip()
    if not stripped:
        return rubric_line
    return f"{rubric_line}\n\n{stripped}"


def inject_provenance_into_notes(
    notes_path: Path,
    folios: list[FolioRecord],
    *,
    repo_root: Path,
    unit_rel_docsrc: str,
    base_text: str | None = None,
    write: bool = True,
) -> str:
    """Insert or refresh the zero-table GitHub provenance colophon in ``notes_path``."""
    colophon_rst = render_provenance_colophon(
        folios,
        repo_root=repo_root,
        gh_org="geometor",
        gh_repo="ceva",
        gh_branch="main",
        unit_rel_docsrc=unit_rel_docsrc,
    ).strip()
    block = f"{PROVENANCE_BEGIN}\n\n{colophon_rst}\n\n{PROVENANCE_END}\n"
    if base_text is not None:
        existing = base_text
    else:
        existing = notes_path.read_text(encoding="utf-8") if notes_path.is_file() else ""

    if PROVENANCE_BEGIN in existing and PROVENANCE_END in existing:
        pattern = re.compile(
            re.escape(PROVENANCE_BEGIN) + r".*?" + re.escape(PROVENANCE_END) + r"\n?",
            re.DOTALL,
        )
        updated = pattern.sub(block, existing, count=1)
    elif PROVENANCE_BEGIN in existing:
        pattern = re.compile(re.escape(PROVENANCE_BEGIN) + r".*\Z", re.DOTALL)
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
            while i < len(lines) and (
                lines[i].startswith(opt_indent) and lines[i].strip().startswith(":")
            ):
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


def _sync_book_root_companions(
    book_dir: Path,
    smap: dict[str, Any],
    *,
    write: bool,
    diffs: list[str],
    written: list[str],
) -> None:
    """Synchronize book-root ``title-la.rst`` and ``summary.rst`` with ``structure_map.json``."""
    book_root = smap.get("book_root")
    sections = smap.get("sections") or {}
    if not isinstance(book_root, dict):
        return

    title_la_path = book_dir / "title-la.rst"
    if title_la_path.is_file():
        meta, anchors, _h1, body = _split_rst_document(title_la_path.read_text(encoding="utf-8"))
        meta = _upsert_meta_fields(
            meta,
            {
                "title": str(book_root["title_la"]),
                "breadcrumb_title": str(book_root["breadcrumb_la"]),
            },
        )
        # Update Conspectus Totius Operis section headings to authentic Latin titles
        sec_order = (
            "statica_prolegomena",
            "liber_primus",
            "liber_secundus",
            "appendix_geometrica",
        )
        lines = body.splitlines()
        new_lines: list[str] = []
        i = 0
        while i < len(lines):
            if (
                i + 3 < len(lines)
                and lines[i + 1].strip()
                and set(lines[i + 1].strip()) == {"~"}
                and len(lines[i + 1].strip()) >= 3
            ):
                matched_sec = None
                for sk in sec_order:
                    la_anc = sections.get(sk, {}).get("la_anchor", "")
                    if la_anc and la_anc in lines[i + 3]:
                        matched_sec = sections[sk]
                        break
                if matched_sec:
                    sec_title = str(matched_sec["title_la"])
                    new_lines.append(sec_title)
                    new_lines.append("~" * max(3, len(sec_title)))
                    i += 2
                    continue
            new_lines.append(lines[i])
            i += 1
        rendered_tla = _render_rst_document(meta, anchors, str(book_root["title_la"]), "\n".join(new_lines))
        _write_if_changed(title_la_path, rendered_tla, write=write, book_dir=book_dir, diffs=diffs, written=written)

    root_sum_path = book_dir / "summary.rst"
    if root_sum_path.is_file():
        meta, anchors, _h1, body = _split_rst_document(root_sum_path.read_text(encoding="utf-8"))
        sum_title = str(book_root["summary_title"])
        meta = _upsert_meta_fields(meta, {"title": sum_title})
        body = _upsert_leading_rubric(body, str(book_root.get("summary_rubric") or ""))
        rendered_sum = _render_rst_document(meta, anchors, sum_title, body)
        _write_if_changed(root_sum_path, rendered_sum, write=write, book_dir=book_dir, diffs=diffs, written=written)


def _sync_section_companions(
    book_dir: Path,
    smap: dict[str, Any],
    la_anchor_to_title: dict[str, str],
    en_anchor_to_title: dict[str, str],
    *,
    write: bool,
    diffs: list[str],
    written: list[str],
) -> None:
    """Synchronize ``la.rst``, ``summary.rst``, and ``notes.rst`` on all four section containers."""
    sections = smap.get("sections") or {}
    for sec_slug, sec_meta in sections.items():
        sec_dir = book_dir / sec_slug
        if not sec_dir.is_dir():
            continue

        # Section la.rst
        la_path = sec_dir / "la.rst"
        if la_path.is_file():
            meta, anchors, _h1, body = _split_rst_document(la_path.read_text(encoding="utf-8"))
            meta = _upsert_meta_fields(
                meta,
                {
                    "title": str(sec_meta["title_la"]),
                    "breadcrumb_title": str(sec_meta["breadcrumb_la"]),
                },
            )
            rebuilt_lines: list[str] = []
            for ln in body.splitlines():
                m_ref = _REF_BULLET_RE.match(ln)
                if m_ref and m_ref.group(3) in la_anchor_to_title:
                    rebuilt_lines.append(
                        f"{m_ref.group(1)}{la_anchor_to_title[m_ref.group(3)]} {m_ref.group(2)}"
                    )
                else:
                    rebuilt_lines.append(ln)
            rendered = _render_rst_document(meta, anchors, str(sec_meta["title_la"]), "\n".join(rebuilt_lines))
            _write_if_changed(la_path, rendered, write=write, book_dir=book_dir, diffs=diffs, written=written)

        # Section summary.rst
        sum_path = sec_dir / "summary.rst"
        if sum_path.is_file():
            meta, anchors, _h1, body = _split_rst_document(sum_path.read_text(encoding="utf-8"))
            sum_title = f"{sec_meta['title_en']} · Summary"
            meta = _upsert_meta_fields(
                meta,
                {
                    "title": sum_title,
                    "breadcrumb_title": f"{sec_meta['breadcrumb_en']} (Summary)",
                },
            )
            # Update explicit :ref:`Old Title <anchor>` links in statica_prolegomena/summary.rst
            def _replace_en_ref(match: re.Match[str]) -> str:
                anc = match.group(2)
                if anc in en_anchor_to_title:
                    return f":ref:`{en_anchor_to_title[anc]} <{anc}>`"
                return match.group(0)

            body = re.sub(r":ref:`([^<`]+?)\s*<([^>]+)>`", _replace_en_ref, body)
            body = _upsert_leading_rubric(body, str(sec_meta.get("topic") or ""))
            rendered = _render_rst_document(meta, anchors, sum_title, body)
            _write_if_changed(sum_path, rendered, write=write, book_dir=book_dir, diffs=diffs, written=written)

        # Section notes.rst
        notes_path = sec_dir / "notes.rst"
        if notes_path.is_file():
            meta, anchors, _h1, body = _split_rst_document(notes_path.read_text(encoding="utf-8"))
            notes_title = f"{sec_meta['title_en']} · Notes"
            meta = _upsert_meta_fields(
                meta,
                {
                    "title": notes_title,
                    "breadcrumb_title": f"{sec_meta['breadcrumb_en']} (Notes)",
                },
            )
            body = _upsert_leading_rubric(
                body,
                str(sec_meta.get("notes_topic") or sec_meta.get("topic") or ""),
            )
            rendered = _render_rst_document(meta, anchors, notes_title, body)
            _write_if_changed(notes_path, rendered, write=write, book_dir=book_dir, diffs=diffs, written=written)


def assemble_edition(
    repo_root: Path | None = None,
    *,
    write: bool = True,
    write_la: bool = True,
) -> dict[str, Any]:
    """Audit and compile all 71 atomic leaves and containers of *De lineis rectis* (1678)."""
    root = (repo_root or default_repo_root()).resolve()
    edition_dir = root / "resources" / EDITION_SLUG
    book_dir = root / "docsrc" / EDITION_SLUG
    smap = load_structure_map(edition_dir)
    units_meta: dict[str, dict[str, str]] = smap.get("units", {}) if isinstance(smap, dict) else {}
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

    diffs: list[str] = []
    written: list[str] = []
    la_anchor_to_title: dict[str, str] = {}
    en_anchor_to_title: dict[str, str] = {}

    # Sync declarative .. collection:: containers (book root + 4 sections)
    collections_spec = smap.get("collections") or []
    collections_report = (
        sync_collection_containers(book_dir, collections_spec, write=write)
        if isinstance(collections_spec, list) and collections_spec
        else []
    )
    for item in collections_report:
        if item.get("changed"):
            rel_p = str(item.get("path") or "")
            if write:
                written.append(rel_p)
            else:
                diffs.append(rel_p)

    units_report: list[dict[str, Any]] = []
    for unit_id in leaves:
        unit_dir = root / "docsrc" / unit_id
        la_path = unit_dir / "la.rst"
        en_path = unit_dir / "index.rst"
        sum_path = unit_dir / "summary.rst"
        notes_path = unit_dir / "notes.rst"
        folios = grouped.get(unit_id, [])
        if not folios:
            raise ValueError(f"No transcribed folios found for unit {unit_id}")

        umeta = units_meta.get(unit_id, {})
        is_tabulae = unit_id == f"{EDITION_SLUG}/appendix_geometrica/tabulae"
        is_frontispiece = unit_id == f"{EDITION_SLUG}/statica_prolegomena/frontispiece"
        folio_ids = [r.folio_id for r in folios]

        # Record anchors -> authoritative titles for section companion sync
        if la_path.is_file():
            _m_la, anc_la, cur_la_h1, _b_la = _split_rst_document(la_path.read_text(encoding="utf-8"))
            title_la = umeta.get("title_la") or cur_la_h1
            for a in anc_la:
                la_anchor_to_title[a] = title_la
        else:
            title_la = umeta.get("title_la") or unit_dir.name

        if en_path.is_file():
            _m_en, anc_en, cur_en_h1, _b_en = _split_rst_document(en_path.read_text(encoding="utf-8"))
            title_en = umeta.get("title_en") or cur_en_h1
            for a in anc_en:
                en_anchor_to_title[a] = title_en
        else:
            title_en = umeta.get("title_en") or unit_dir.name

        bc_en = umeta.get("breadcrumb_en") or title_en
        bc_la = umeta.get("breadcrumb_la") or title_la
        topic = umeta.get("topic") or ""
        excerpt = umeta.get("excerpt") or ""

        # 1. Compile / sync Latin primary track (la.rst)
        if write_la and la_path.is_file():
            la_existing = la_path.read_text(encoding="utf-8")
            la_meta, la_anchors, _cur_h1, la_body = _split_rst_document(la_existing)
            la_meta = _upsert_meta_fields(
                la_meta,
                {"title": title_la, "breadcrumb_title": bc_la},
                folio_ids=folio_ids,
                preserve_extra_folios=is_tabulae,
            )
            if is_tabulae:
                tab_body = _ensure_archival_plate_class(la_body, inverted_art_files)
                tab_body = migrate_inline_folios_to_frontmatter(tab_body)
                tab_body = tab_body.replace(
                    "**TABVLAE DECEM AENEAE (TAB. I–X, FIGG. 1–85)**",
                    "**TABVLAE I–X**",
                )
                final_la = _render_rst_document(la_meta, la_anchors, title_la, tab_body)
            else:
                compiled = assemble_unit_folios(
                    folios,
                    edition_slug="",
                    heading=title_la,
                    canonical_id="",
                    order=None,
                    track_type="la",
                    rst_class="latin-source",
                    anchor="",
                    skip_leading_headings=False,
                )
                compiled = strip_superseded_png_pictures(compiled, [*folios, *all_plate_records])
                compiled = _ensure_archival_plate_class(compiled, inverted_art_files)
                h1_block = _rst_h1(title_la)
                body_start = compiled.find(h1_block)
                compiled_body = (
                    compiled[body_start + len(h1_block) :].strip()
                    if body_start != -1
                    else compiled.strip()
                )
                final_la = _render_rst_document(la_meta, la_anchors, title_la, compiled_body)
            _write_if_changed(la_path, final_la, write=write, book_dir=book_dir, diffs=diffs, written=written)

        # 2. Sync unit graphics (when writing)
        if write:
            if is_tabulae:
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
            else:
                sync_unit_graphics(
                    folios,
                    unit_dir,
                    invert_art_pngs=True,
                    prune_superseded_pngs=True,
                )
                for png_path in sorted(unit_dir.glob("*.g*.png")):
                    if png_path.name not in inverted_art_files and png_path.with_suffix(".svg").is_file():
                        png_path.unlink()

        # 3. Sync English primary track (index.rst)
        if write_la and en_path.is_file():
            en_existing = en_path.read_text(encoding="utf-8")
            en_meta, en_anchors, _cur_h1, en_body = _split_rst_document(en_existing)
            en_updates = {"title": title_en, "breadcrumb_title": bc_en}
            if excerpt:
                en_updates["excerpt"] = excerpt
            en_meta = _upsert_meta_fields(
                en_meta,
                en_updates,
                folio_ids=folio_ids,
                preserve_extra_folios=is_tabulae,
            )
            if not is_tabulae:
                en_body = strip_superseded_png_pictures(en_body, [*folios, *all_plate_records])
            en_body = _ensure_archival_plate_class(en_body, inverted_art_files)
            en_body = migrate_inline_folios_to_frontmatter(en_body)
            final_en = _render_rst_document(en_meta, en_anchors, title_en, en_body)
            _write_if_changed(en_path, final_en, write=write, book_dir=book_dir, diffs=diffs, written=written)

        # 4. Sync summary.rst (clean heading + topic rubric + synced folios)
        if write_la and sum_path.is_file():
            sum_existing = sum_path.read_text(encoding="utf-8")
            sum_meta, sum_anchors, _cur_h1, sum_body = _split_rst_document(sum_existing)
            sum_title = f"{title_en} · Summary"
            sum_meta = _upsert_meta_fields(
                sum_meta,
                {"title": sum_title, "breadcrumb_title": f"{bc_en} (Summary)"},
                folio_ids=folio_ids,
                preserve_extra_folios=is_tabulae,
            )
            sum_body = migrate_inline_folios_to_frontmatter(sum_body)
            sum_body = _upsert_leading_rubric(sum_body, topic)
            final_sum = _render_rst_document(sum_meta, sum_anchors, sum_title, sum_body)
            _write_if_changed(sum_path, final_sum, write=write, book_dir=book_dir, diffs=diffs, written=written)

        # 5. Sync notes.rst (clean heading + topic rubric + zero-table provenance colophon)
        if notes_path.is_file():
            notes_existing = notes_path.read_text(encoding="utf-8")
            notes_meta, notes_anchors, _cur_h1, notes_body = _split_rst_document(notes_existing)
            notes_title = f"{title_en} · Notes"
            notes_meta = _upsert_meta_fields(
                notes_meta,
                {"title": notes_title, "breadcrumb_title": f"{bc_en} (Notes)"},
                folio_ids=folio_ids,
                preserve_extra_folios=(is_tabulae or is_frontispiece),
            )
            notes_body = migrate_inline_folios_to_frontmatter(notes_body)
            notes_body = _upsert_leading_rubric(notes_body, topic)
            rendered_notes = _render_rst_document(notes_meta, notes_anchors, notes_title, notes_body)
            final_notes = inject_provenance_into_notes(
                notes_path,
                folios,
                repo_root=root,
                unit_rel_docsrc=unit_id,
                base_text=rendered_notes,
                write=False,
            )
            _write_if_changed(notes_path, final_notes, write=write, book_dir=book_dir, diffs=diffs, written=written)

        units_report.append(
            {
                "unit_id": unit_id,
                "folios": folio_ids,
            }
        )

    # Sync book root companions and section container companions
    if write_la:
        _sync_book_root_companions(book_dir, smap, write=write, diffs=diffs, written=written)
        _sync_section_companions(
            book_dir,
            smap,
            la_anchor_to_title,
            en_anchor_to_title,
            write=write,
            diffs=diffs,
            written=written,
        )

    if write:
        for extra_rst in sorted(book_dir.rglob("*.rst")):
            txt = extra_rst.read_text(encoding="utf-8")
            if ".. folio::" in txt:
                migrated = migrate_inline_folios_to_frontmatter(txt)
                extra_rst.write_text(migrated, encoding="utf-8")

    return {
        "edition": EDITION_SLUG,
        "audit": audit,
        "units": units_report,
        "collections": collections_report,
        "diffs": diffs,
        "written": written,
        "ok": bool(audit.get("ok")) and (write or not diffs),
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for the GEOMETOR Ceva folio-to-codex assembler."""
    parser = argparse.ArgumentParser(description="GEOMETOR Ceva auditable folio-to-codex assembler")
    parser.add_argument("--repo", type=Path, default=default_repo_root(), help="Path to ceva repository root")
    parser.add_argument("--check", action="store_true", help="Dry-run audit and assembly without writing files")
    parser.add_argument("--notes-only", action="store_true", help="Refresh provenance colophons only without rewriting tracks")
    args = parser.parse_args(argv)

    report = assemble_edition(args.repo, write=not args.check, write_la=not args.notes_only)
    audit = report["audit"]
    mode = "DRY-RUN" if args.check else "ASSEMBLED"
    print(
        f"[{mode}] {report['edition']}: {audit['content_folios']}/{audit['total_scans']} content folios, "
        f"graphics={audit['total_graphics']}, audit_ok={audit['ok']}, diffs={len(report['diffs'])}"
    )
    for unit in report["units"]:
        print(f"  - {unit['unit_id']} ({','.join(unit['folios'])})")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
