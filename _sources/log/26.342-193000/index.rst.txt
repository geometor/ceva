:date: 26.342-193000
:author: phi
:type: log
:tags: release, v0.3.0

=======================================================================================
Pure Resource-Root Assembly, Field :subtitle: Metadata & Enunciation Alignment (v0.3.0)
=======================================================================================

* **changed**: Exported all 71 atomic leaf tracks (``en/``, ``summary/``, ``notes/``, ``la/appendix_geometrica__tabulae.rst``) and 48 apparatus/companion RSTs into ``resources/de_lineis_rectis/``, eliminated in-place ``docsrc/`` reads in ``assemble.py``, and replaced prose topic ``.. rubric::`` injections with frontmatter ``:subtitle:`` metadata.
* **fixed**: Stripped case-insensitive repeated proposition lead labels and multi-line single-asterisk toggles inside ``.. enunciation::`` blocks, separated jammed H1 subtitles cleanly, and scrubbed inline folio leaks from ``tabulae``.
* **verified**: Updated ``tests/test_assemble.py`` and ``tests/test_title_parity.py`` for zero-``docsrc`` assembly and ``H1`` + ``:subtitle:`` parity (**16/16 tests pass**, ``publish assemble --check`` 0 diffs, clean HTML build & EPUB 3).
