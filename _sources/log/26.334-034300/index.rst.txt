:type: log
:date: 26.334-034300
:author: phi ARCHITECT
:tags: scriptorium, folio-audit, release

Auditable 102-Folio 1678 Milan Vision Pipeline & Assembly (v0.2.0)
==================================================================

.. summary::

   ``geometor-ceva`` v0.2.0 brings Giovanni Ceva's *De lineis rectis se invicem
   secantibus statica constructio* (Milan: Ludovico Monza, 1678) onto the
   auditable ``src/`` folio-to-codex pipeline—102/102 content folios visually
   transcribed and verified, all 71 atomic leaves compiled with GitHub
   provenance tables, omitted Latin passages restored, and zero strict audit
   issues or Sphinx warnings.

Summary of Changes
------------------

- **100% Multimodal Scan Transcription**: Visually transcribed all 102 content
  folios (``0010``, ``0012``–``0102``, plus all 10 folding copperplate sheets
  ``Tabulae I–X``) directly from the BNCF Florence 300-DPI scans, restoring
  omitted clauses in Book I Props. I/III/X/XI, Book II Props. IX/XV, and
  Appendix Prop. IV, correcting the Book I Prop. VIII ratio typo (``CF ad CD``),
  and confirming ``0077.g1.png`` as a woodcut fruit-basket tailpiece (85/85
  geometric figures 100% vectorized).
- **Deterministic ``src/`` Assembly & Structure Cleanup**: Added
  ``src/geometor/ceva/assemble.py``, ``structure_map.json`` (126 scans),
  ``resources/folio_reviews.json`` (102/102 verified), root ``summary.rst``,
  ``tests/test_assemble.py``, removed 91 stale OCR dumps, and eliminated 4
  duplicate container ``toctree`` declarations.
- **Verification**: ``pytest`` **12/12 passed**, ``ruff check`` clean,
  ``publish folio-links`` 126/126 tracked (493/493 directives, 302/302 badges),
  ``publish audit-book --strict`` exit 0, and ``publish build --clean`` **0 warnings**.
