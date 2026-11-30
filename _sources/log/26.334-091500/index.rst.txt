:order: 2
:title: Inverted Baroque Art Plates, Vector-Only Figures & Footer Folio Navigation (v0.2.1)
:date: 2026-11-30

=====================================================================================
Inverted Baroque Art Plates, Vector-Only Figures & Footer Folio Navigation (v0.2.1)
=====================================================================================

Upgraded the *De lineis rectis se invicem secantibus statica constructio* (1678) Book Codex to ``photon-platform/publish`` ``v0.9.0`` + ``v0.10.0`` standards:

* **Curated Inverted Art Plates (16 PNGs) & Vector-Only Figures (85 SVGs)**: Inverted the 6 baroque woodcuts/engravings (title page ``0010.g1``, rose ornament ``0010.g2``, decorative headpieces ``0012.g1`` & ``0015.g1``, fruit-basket tailpiece ``0077.g1``, and Ludovico Monza's eagle colophon ``0101.g1``) and all 10 full folding copperplate sheets (``Tabulae I–X``, ``0103.g0``–``0121.g0``) to crisp white-on-black dark-theme plates tagged with ``:class: archival-plate``. Replaced all 85 routine proposition diagram bitmaps in ``docsrc/`` with calibrated five-layer ``.euclid-graphic`` ``.g*.svg`` vector plates while preserving all 101 original archival crops in ``resources/de_lineis_rectis/folios/``.
* **Footer Folio Navigation & Unbroken Prose**: Migrated every inline ``.. folio::`` directive across all 71 four-track atomic leaves, 4 section containers, and title pages into frontmatter ``:folios:`` metadata rendered as clickable source-folio links in the Book Codex bottom navigation bar, preserving 100% traceability across all 126 digitized scans (``0001``–``0126``).
