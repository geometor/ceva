=========
Changelog
=========


0.3.0 (2026-12-08)
------------------

- **changed**: Exported all 71 atomic leaf tracks (``en/``, ``summary/``, ``notes/``, ``la/appendix_geometrica__tabulae.rst``) and 48 apparatus/companion RSTs into ``resources/de_lineis_rectis/``, eliminated in-place ``docsrc/`` reads in ``assemble.py``, and replaced prose topic ``.. rubric::`` injections with frontmatter ``:subtitle:`` metadata.
- **fixed**: Stripped case-insensitive repeated proposition lead labels and multi-line single-asterisk toggles inside ``.. enunciation::`` blocks, separated jammed H1 subtitles cleanly, and scrubbed inline folio leaks from ``tabulae``.
- **verified**: Updated ``tests/test_assemble.py`` and ``tests/test_title_parity.py`` for zero-``docsrc`` assembly and ``H1`` + ``:subtitle:`` parity (**16/16 tests pass**, ``publish assemble --check`` 0 diffs, clean HTML build & EPUB 3).

0.2.5 (2026-12-06)
------------------

- **Publication-Grade Title & Track-Language Parity**: Verified all 71 leaves, 4 section containers, and book root against the 1678 Milan *editio princeps* scans and folio transcriptions, stripping invented topical English subtitles, 8 invented Latin parenthetical glosses, and ``(Latine)`` breadcrumbs in favor of Ceva's exact 1678 structural labels (``Propositio I · Problema I · Elementum I`` / ``Proposition I — Problem I, Element I``, etc.), moving all rich topic descriptions into ``:excerpt:`` collection cards and ``.. rubric::`` headers inside ``summary.rst`` and ``notes.rst``.
- **Folio Fidelity & Provenance Colophon**: Fixed duplicate H1 underlines in ``folios/{0052,0078}.rst`` and stray catchword ``par-`` in ``folios/0076.rst``, upgraded ``src/geometor/ceva/assemble.py`` to emit compact ``.. container:: provenance-colophon`` blocks via ``render_provenance_colophon``, preserved clean ``docsrc/sources/`` without ``_stats.rst.inc``, and added ``tests/test_title_parity.py``.
- **Verification**: Passed ``publish assemble --check`` (``diffs=[]``), ``publish audit-book --strict`` (``0`` errors/warnings), ``publish folio-links`` (648/648 badges resolved), ``pytest`` (16 passed), ``ruff`` (``0`` issues), title-parity validation (``0`` issues), and ``publish build --clean`` (``0`` warnings).

0.2.4 (2026-12-03)
------------------

- **Right Margin Rail Marginalia Pilot (``publish v0.13.0``)**: Migrated all **11** 1678 printed marginalia in *De lineis rectis* Book II, Prop. IX & Lemmas IV–V (``resources/de_lineis_rectis/folios/0062.rst``–``0063.rst``) from bottom footnotes to native ``:margin:`` sidenotes (including live InterSphinx cross-reference ``2. sexti. <euclid:vi.2>``), deterministically reassembled ``docsrc/de_lineis_rectis/liber_secundus/prop_09/la.rst``, and verified zero Sphinx warnings.

0.2.3 (2026-12-01)
------------------

- **Declarative Collection Container Assembly**: Wired all 5 Book Codex ``.. collection::`` container pages into ``structure_map.json["collections"]`` so ``publish assemble`` deterministically builds every book/chapter container and live ``docsrc/sources/_stats.rst.inc`` coverage stats from source (0 diffs under ``--check``).

0.2.2 (2026-12-01)
------------------

- **changed**: Refine Book Codex collection navigation (removing contrived manual TOCs while preserving authentic historical printed tables of contents), enrich collection cards with curated plain-text ``:excerpt:`` descriptions and representative ``:card_image:`` graphics, and wire Euclid references to canonical ``geometor/euclid`` InterSphinx records via ``publish v0.11.0``.

0.2.1 (2026-11-30)
------------------

- **changed**: Adopted ``photon-platform/publish`` ``v0.9.0`` + ``v0.10.0`` Book Codex standards — retained and inverted the **16** curated 1678 baroque artworks (6 woodcuts/engravings including the title page ``0010.g1``, rose ornament ``0010.g2``, headpieces ``0012.g1``/``0015.g1``, tailpiece ``0077.g1``, and Ludovico Monza colophon eagle ``0101.g1``, plus all 10 full folding copperplate sheets ``Tabulae I–X`` ``0103.g0``–``0121.g0``) as dark-theme white-on-black plates (``:class: archival-plate``), promoted all **85** proposition diagrams (Figs. 1–85) to vector-only interactive ``.euclid-graphic`` ``.g*.svg`` plates in ``docsrc/`` (preserving all 101 original ink-on-paper crops in ``resources/``), updated the book hero card to ``0103.g5.svg`` (``:media_style: vector``), removed all inline ``.. folio::`` directives across the codex in favor of unbroken prose, and moved all 126 source folio links into ``:folios:`` frontmatter rendered in the Book Codex bottom navigation bar.

0.2.0 (2026-11-30)
------------------

- **added**: Visually transcribed all 102 content folios of the 1678 Milan Ludovico Monza *editio princeps* (``0010``, ``0012``–``0102``, plus all 10 folding copperplate rectos ``Tabulae I–X``, ``0103``–``0121``) from BNCF 300-DPI scans into ``resources/de_lineis_rectis/folios/<NNNN>.{rst,notes.rst}``, generated ``structure_map.json`` (126 scans) and ``resources/folio_reviews.json`` (102/102 verified), seeded 15 JSON manifests covering all 101 archival graphics (85 calibrated SVGs, 10 plate sheets, 6 woodcut ornaments including confirmed fruit-basket tailpiece ``0077.g1.png``), built ``src/geometor/ceva/assemble.py`` and ``tests/test_assemble.py``, added book-level ``docsrc/de_lineis_rectis/summary.rst``, and injected GitHub PR provenance tables into all 71 leaf ``notes.rst`` files.
- **fixed**: Restored omitted Latin clauses and a ratio typo caught by direct scan vision across Book I Props. I/III/VIII/X/XI, Book II Props. IX/XV, and Appendix Prop. IV, recovered all printed marginal citations and 21 Errata rows, and removed 4 duplicate ``.. toctree::`` directives from container landing pages.
- **removed**: Purged 91 stale raw OCR ``extracted_text/`` dumps.

0.1.5 (2026-11-29)
------------------

- Removed legacy ``mathjax3_config`` override from ``docsrc/conf.py`` to inherit ``photon-platform/publish`` ``v0.6.0`` MathJax v4 click-to-zoom and unified ``GeometorStage`` assets; refreshed social banners and rebuilt documentation.

0.1.4 (2026-11-15)
------------------

- Rebuilt codex documentation with ``photon-platform/publish`` ``v0.4.6`` so every inline ``.euclid-graphic`` SVG carries explicit ``viewBox`` pixel dimensions, per-diagram scoped ``<style>`` rules, and Nocturnal Codex dark/light theme parity.

0.1.3 (2026-11-15)
------------------

- Ensure canonical GEOMETOR ``logo.png`` and ``favicon.ico`` brand assets are provisioned in ``docsrc/_static/`` and rendered in site headers and browser tabs.

0.1.2 (2026-11-14)
------------------

- Standardized top-level ``About`` page (``docsrc/about/index.rst`` promoted to top header ``:order: 10``) with the three-pillar GEOMETOR semantic-extraction mission and archival provenance; retired ``docsrc/mission/`` stubs cleanly into Home and ``About``.

0.1.1 (2026-11-14)
------------------

- **changed**: Standardized Book Title Page, top-level Header Navigation (``Book``, ``People``, ``Bibliography``, ``Usage``), Reader's Guide (``docsrc/usage/``), featured Author/Translator profiles in ``People``, and English structural terminology.

0.1.0 (2026-11-12)
------------------

* **Exact Symbolic ``geometor.ceva`` Engine**:

  * ``static_barycentrics``: Exact signed static-barycentric solver ``solve_static_barycentrics`` over $\mathbb{Q}$ and symbolic rings, canonical center suite ($X(1), X(2), X(4), X(6), X(7), X(8), J_A$) on Heronian $\triangle(13, 14, 15)$, ``@proposition`` models for interior/exterior concurrency (``F - A``), isotomic conjugation ($X(7) \leftrightarrow X(8)$), and Cevian–Menelaus harmonic ranges $(B, C; D, D') = -1$, plus radical-free **Spread Ceva's Theorem** ``verify_spread_ceva``.
  * ``polygon_tetrahedron``: Odd $(2m + 1)$-gon Ceva verifier and ``@proposition("Ceva.LibII.Pentagon")`` constructor, Borelli–Serenus circumscribed circle/ellipse *Lemma I* prover, 3D skew-quadrilateral (*Elementum V Coroll.*) and 7-line tetrahedral equilibrium (*Liber Primus, Prop. XXIII*) solvers, and *Appendix Geometrica* Hippocratean lune, cylindrical *ungula* ($\frac{2}{3}$ prism), hemisphere ($5:3$), and paraboloid ($2:1$) verifiers.

* **Four-Unit Four-Track Bilingual Book Codex (``docsrc/de_lineis_rectis/``)**:

  * Complete ``-en.rst``, ``-la.rst``, ``-summary.rst``, and ``-notes.rst`` tracks across Units I–IV (*Static Foundations & Negative Weights*, *Liber Primus Ceva–Menelaus & Spread Ceva*, *3D Tetrahedra, Circumscribed Conics & Odd Polygons*, and *Appendix Geometrica & Indivisibles Caution*).
  * **8** interactive ``.euclid-graphic`` SVG plates generated by ``scripts/build_figures.py``.
  * Scholarly apparatus registries (26 persons, 18 primary & modern citations, 16 Latin/mathematical glossary entries, and 11 cross-corpus GEOMETOR concordances).
