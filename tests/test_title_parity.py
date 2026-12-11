"""Publication-grade 1678 primary-source title parity and RST heading hygiene tests."""

from __future__ import annotations

import json
import re
from pathlib import Path

from geometor.ceva.assemble import (
    EDITION_SLUG,
    _split_ceva_title,
    discover_atomic_leaves,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DOC_BOOK = REPO_ROOT / "docsrc" / EDITION_SLUG
SMAP_PATH = REPO_ROOT / "resources" / EDITION_SLUG / "structure_map.json"

_META_LINE_RE = re.compile(r"^:([a-zA-Z0-9_-]+):(?!`)\s*(.*)$")
_UNDERLINE_RE = re.compile(r"^([=\-~^\"+#*`])\1{2,}$")

_FORBIDDEN_EN_TITLE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r":math:"),
    re.compile(r"\bTwelfth-Semicircle\b", re.IGNORECASE),
    re.compile(r"\bMenelaus\s+Transversal\b", re.IGNORECASE),
    re.compile(r"\b(?:Interior|Exterior)\s+Ceva\b", re.IGNORECASE),
    re.compile(r"\bConverse\s+of\s+Ceva\b", re.IGNORECASE),
    re.compile(r"\bOptical\s+Rangefinder\b", re.IGNORECASE),
    re.compile(r"\bHippocrates\b", re.IGNORECASE),
    re.compile(r"\bHemisphere\b", re.IGNORECASE),
    re.compile(r"\bParaboloid\b", re.IGNORECASE),
    re.compile(r"\bTetrahedron\b", re.IGNORECASE),
    re.compile(r"\bCylindrical\s+Hoof\b", re.IGNORECASE),
    re.compile(r"\bHyperbolic\s+(?:Annulus|Conoid|Solid|Plane)\b", re.IGNORECASE),
    re.compile(r"\bIndivisibles\b", re.IGNORECASE),
    re.compile(r"\bBNCF\b"),
    re.compile(r"\bCaravaggio\b", re.IGNORECASE),
    re.compile(r"\bIncenter\b", re.IGNORECASE),
    re.compile(r"\bSkew\s+Quadrilateral\b", re.IGNORECASE),
    re.compile(r"\bCombinatorial\s+Cases\b", re.IGNORECASE),
    re.compile(r"\bLudovico\s+Monza\b", re.IGNORECASE),
    re.compile(r"\bFolding\s+Copperplate\b", re.IGNORECASE),
)

_FORBIDDEN_LA_TITLE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r":math:"),
    re.compile(r"\(Latine\)", re.IGNORECASE),
    re.compile(r"—\s*Latin\b", re.IGNORECASE),
    re.compile(r"\b(?:Title|Page|Dedication|Preface|Axioms|Lemmas|Book|Proposition|Theorem|Problem|Plates|Summary|Notes)\b"),
    re.compile(r"\b(?:Converse|Tetrahedron|Lune|Ungula|Hemisphere|Paraboloid|Infinite|Solid|Rangefinder|Incenter)\b"),
    re.compile(r"\bConuersa\s+Ceuae\b", re.IGNORECASE),
    re.compile(r"\bMeniscus\s+Hippocratis\b", re.IGNORECASE),
    re.compile(r"\bVngula\s+Cylindrica\b", re.IGNORECASE),
    re.compile(r"\bAnnulus\s+Hyperbolicus\b", re.IGNORECASE),
    re.compile(r"\bConoides\s+(?:Hyperbolicum|Parabolicum)\b", re.IGNORECASE),
    re.compile(r"\bSolidum\s+Hyperbolicum\b", re.IGNORECASE),
    re.compile(r"\bCentrum\s+Grauitatis\b", re.IGNORECASE),
    re.compile(r"\bde\s+Methodo\s+Indiuisibilium\b", re.IGNORECASE),
    re.compile(r"\bde\s+Sectionibus\s+Conicis\b", re.IGNORECASE),
    re.compile(r"\bLudouici\s+Montiae\b", re.IGNORECASE),
    re.compile(r"\bMediolani\b", re.IGNORECASE),
    re.compile(r"\bDecem\s+Aeneae\b", re.IGNORECASE),
)

_FORBIDDEN_AUX_PREFIX_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r":math:"),
    re.compile(r"\bAI\s+SUMMARY\b"),
    re.compile(r"\bTRANSLATION\s+NOTES\b"),
    re.compile(r"^SUMMARY\s*:"),
    re.compile(r"^NOTES\s*:"),
)


def _parse_frontmatter(text: str) -> dict[str, str]:
    """Parse leading RST ``:key: value`` metadata lines into a dictionary."""
    meta: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            if meta:
                break
            continue
        m = _META_LINE_RE.match(stripped)
        if m:
            meta[m.group(1).strip()] = m.group(2).strip()
        else:
            break
    return meta


def _extract_headings(text: str, rel_label: str) -> list[tuple[str, str, int]]:
    """Return ``(title_text, underline_char, line_no)`` for every RST heading and assert underline length."""
    lines = text.splitlines()
    headings: list[tuple[str, str, int]] = []
    i = 0
    n = len(lines)
    while i < n:
        s = lines[i].strip()
        if (
            i + 2 < n
            and _UNDERLINE_RE.match(s)
            and lines[i + 1].strip()
            and _UNDERLINE_RE.match(lines[i + 2].strip())
            and lines[i + 2].strip()[0] == s[0]
        ):
            title = lines[i + 1].strip()
            assert len(s) >= len(title), f"{rel_label}:{i + 1}: short overline for {title!r}"
            assert len(lines[i + 2].strip()) >= len(title), (
                f"{rel_label}:{i + 3}: short underline for {title!r}"
            )
            headings.append((title, s[0], i + 2))
            i += 3
            continue
        if (
            i + 1 < n
            and s
            and not s.startswith((":", ".."))
            and _UNDERLINE_RE.match(lines[i + 1].strip())
        ):
            ul = lines[i + 1].strip()
            assert len(ul) >= len(s), (
                f"{rel_label}:{i + 2}: short underline for {s!r} ({len(ul)} < {len(s)})"
            )
            headings.append((s, ul[0], i + 1))
            i += 2
            continue
        i += 1
    return headings


def test_book_root_and_section_container_title_parity() -> None:
    """Verify authentic 1678 titles across book root and all four section containers."""
    smap = json.loads(SMAP_PATH.read_text(encoding="utf-8"))
    book_root = smap["book_root"]
    sections = smap["sections"]

    # Book root tracks
    root_checks = [
        (DOC_BOOK / "index.rst", book_root["title_en"], book_root["breadcrumb_en"]),
        (DOC_BOOK / "title-la.rst", book_root["title_la"], book_root["breadcrumb_la"]),
        (DOC_BOOK / "summary.rst", book_root["summary_title"], None),
    ]
    for path, exp_title, exp_bc in root_checks:
        text = path.read_text(encoding="utf-8")
        meta = _parse_frontmatter(text)
        headings = _extract_headings(text, path.name)
        assert headings and headings[0][0] == exp_title
        assert meta.get("title") == exp_title
        if exp_bc is not None:
            assert meta.get("breadcrumb_title") == exp_bc

    # Four section containers across all four tracks
    for sec_slug, sec_meta in sections.items():
        sec_dir = DOC_BOOK / sec_slug
        expected_tracks = {
            "index.rst": (sec_meta["title_en"], sec_meta["breadcrumb_en"]),
            "la.rst": (sec_meta["title_la"], sec_meta["breadcrumb_la"]),
            "summary.rst": (f"{sec_meta['title_en']} · Summary", f"{sec_meta['breadcrumb_en']} (Summary)"),
            "notes.rst": (f"{sec_meta['title_en']} · Notes", f"{sec_meta['breadcrumb_en']} (Notes)"),
        }
        for fname, (exp_title, exp_bc) in expected_tracks.items():
            path = sec_dir / fname
            text = path.read_text(encoding="utf-8")
            meta = _parse_frontmatter(text)
            headings = _extract_headings(text, f"{sec_slug}/{fname}")
            h1s = [h for h in headings if h[1] == "="]
            assert len(h1s) == 1, f"{sec_slug}/{fname}: expected 1 H1, got {h1s}"
            assert h1s[0][0] == exp_title
            assert meta.get("title") == exp_title
            assert meta.get("breadcrumb_title") == exp_bc
            if fname == "la.rst":
                for pat in _FORBIDDEN_LA_TITLE_PATTERNS:
                    assert not pat.search(exp_title), f"Forbidden pattern in {sec_slug}/la.rst H1: {exp_title!r}"
                    assert not pat.search(exp_bc), f"Forbidden pattern in {sec_slug}/la.rst bc: {exp_bc!r}"
            elif fname == "index.rst":
                for pat in _FORBIDDEN_EN_TITLE_PATTERNS:
                    assert not pat.search(exp_title), f"Forbidden pattern in {sec_slug}/index.rst H1: {exp_title!r}"


def test_all_71_atomic_leaves_1678_title_parity_and_rubrics() -> None:
    """Verify 100% 1678 title parity, pure Latin metadata, and preserved topics across all 71 leaves."""
    smap = json.loads(SMAP_PATH.read_text(encoding="utf-8"))
    units_meta = smap["units"]
    leaves = discover_atomic_leaves(REPO_ROOT)

    assert len(leaves) == 71
    assert set(units_meta.keys()) == set(leaves)

    for unit_id in leaves:
        umeta = units_meta[unit_id]
        unit_dir = REPO_ROOT / "docsrc" / unit_id
        title_en = umeta["title_en"]
        bc_en = umeta["breadcrumb_en"]
        title_la = umeta["title_la"]
        bc_la = umeta["breadcrumb_la"]
        topic = umeta["topic"]
        excerpt = umeta["excerpt"]

        assert topic and len(topic) >= 8
        assert excerpt and len(excerpt) >= 30

        # Primary EN track (index.rst) — H1, substantive :subtitle: (topic), 1678 rubric, and Ceva-voice :excerpt:
        head_en, sub_en = _split_ceva_title(title_en, lang="en")
        en_text = (unit_dir / "index.rst").read_text(encoding="utf-8")
        en_meta = _parse_frontmatter(en_text)
        en_h1s = [h for h in _extract_headings(en_text, f"{unit_id}/index.rst") if h[1] == "="]
        assert len(en_h1s) == 1, f"{unit_id}/index.rst: expected 1 H1, got {en_h1s}"
        assert en_h1s[0][0] == head_en
        assert en_meta.get("title") == head_en
        assert en_meta.get("subtitle", "") == topic
        if sub_en:
            assert f".. rubric:: {sub_en}" in en_text, (
                f"Missing 1678 classification rubric in {unit_id}/index.rst"
            )
        assert en_meta.get("breadcrumb_title") == bc_en
        assert en_meta.get("excerpt") == excerpt
        assert "/_static/figures/" not in en_text
        for pat in _FORBIDDEN_EN_TITLE_PATTERNS:
            assert not pat.search(title_en), f"Invented subtitle in {unit_id}/index.rst: {title_en!r}"
            assert not pat.search(bc_en), f"Invented gloss in {unit_id}/index.rst bc: {bc_en!r}"

        # Primary LA track (la.rst) — H1 + :subtitle: parity
        head_la, sub_la = _split_ceva_title(title_la, lang="la")
        la_text = (unit_dir / "la.rst").read_text(encoding="utf-8")
        la_meta = _parse_frontmatter(la_text)
        la_h1s = [h for h in _extract_headings(la_text, f"{unit_id}/la.rst") if h[1] == "="]
        assert len(la_h1s) == 1, f"{unit_id}/la.rst: expected 1 H1, got {la_h1s}"
        assert la_h1s[0][0] == head_la
        assert la_meta.get("title") == head_la
        assert la_meta.get("subtitle", "") == sub_la
        assert la_meta.get("breadcrumb_title") == bc_la
        for pat in _FORBIDDEN_LA_TITLE_PATTERNS:
            assert not pat.search(title_la), f"Non-Latin / gloss in {unit_id}/la.rst: {title_la!r}"
            assert not pat.search(bc_la), f"Non-Latin / gloss in {unit_id}/la.rst bc: {bc_la!r}"

        # Summary and Notes tracks store proposition topics in :subtitle: (never duplicate prose rubric)
        for fname, suffix in (("summary.rst", "Summary"), ("notes.rst", "Notes")):
            aux_text = (unit_dir / fname).read_text(encoding="utf-8")
            aux_meta = _parse_frontmatter(aux_text)
            aux_h1s = [h for h in _extract_headings(aux_text, f"{unit_id}/{fname}") if h[1] == "="]
            exp_aux_title = f"{title_en} · {suffix}"
            exp_aux_bc = f"{bc_en} ({suffix})"
            assert len(aux_h1s) == 1, f"{unit_id}/{fname}: expected 1 H1, got {aux_h1s}"
            assert aux_h1s[0][0] == exp_aux_title
            assert aux_meta.get("title") == exp_aux_title
            assert aux_meta.get("subtitle") == topic
            assert aux_meta.get("breadcrumb_title") == exp_aux_bc
            assert f".. rubric:: {topic}\n" not in aux_text, (
                f"Redundant topic rubric still present in {unit_id}/{fname}"
            )
            for pat in _FORBIDDEN_AUX_PREFIX_PATTERNS:
                assert not pat.search(exp_aux_title), f"Legacy prefix in {unit_id}/{fname}: {exp_aux_title!r}"


def test_every_book_rst_underline_matches_or_exceeds_heading_length() -> None:
    """Verify every RST heading underline across ``docsrc/de_lineis_rectis/`` is well-formed."""
    rst_files = sorted(DOC_BOOK.rglob("*.rst"))
    assert len(rst_files) >= 300
    for rst_path in rst_files:
        rel = rst_path.relative_to(DOC_BOOK).as_posix()
        text = rst_path.read_text(encoding="utf-8")
        headings = _extract_headings(text, rel)
        assert headings, f"Expected at least one heading in {rel}"
