# GEOMETOR Ceva — Studio Video Production Overlay

> **Project**: `geometor/ceva` — Giovanni Ceva, *De lineis rectis se invicem secantibus statica constructio* (Milan, 1678)
> **Channel**: `@geometor` (`photon-platform/studio`, Mode 1: `slides` at `2560x1440` QHD & `1080x1920` Shorts)
> **Archive**: `gdrive:PHOTON-MEDIA/projects/geometor/ceva`

---

## 1. Visual & Diagram Sources

1. **Calibrated 1678 Copperplate SVGs (`resources/de_lineis_rectis/folios/*.svg`)**:
   - Storyboards reference calibrated 5-layer `.euclid-graphic` SVGs in `../../resources/de_lineis_rectis/folios/`:
     - `0103.g4.svg`: *Elementum I* (Menelaus transversal via suspended lever equilibrium)
     - `0103.g5.svg`: *Elementum II* (Interior cevian concurrency via weights `G, I, H` at vertices `A, E, C`)
     - `0103.g6.svg`: *Elementum III* (Exterior concurrency via signed opposite weight `F - A`)
     - `0103.g7.svg`: *Elementum IV* (Crossed dual-triangle lever balance `✠`)
     - `0107.g28.svg`: *Liber I, Prop. XXIII* (3D tetrahedron 7-line concordance at `O`)
     - `0109.g38.svg`: *Liber II, Prop. I* (Converse of Ceva & inscribed ellipse `( B F I )`)
   - All SVGs adhere to 5-layer `data-layer` order (`graphics`, `highlights`, `elements`, `points`, `labels`) with `--geom-*` tokens and canonical `data-ref` selectors.

2. **Exact Rational Benchmarks (`geometor.ceva`)**:
   - **Heronian Triangle `(13, 14, 15)`**: $A=(5, 12)$, $B=(0, 0)$, $C=(14, 0)$ (`a = BC = 14`, `b = CA = 15`, `c = AB = 13`, area $\Delta = 84$, semiperimeter $s = 21$).
     - Centroid $X(2)$: weights $(1, 1, 1) \to (\tfrac{19}{3}, 4)$
     - Incenter $X(1)$: weights $(14, 15, 13) \to (6, 4)$, inradius $r = 4$
     - Gergonne $X(7)$: weights $(24, 28, 21) \to (\tfrac{451}{73}, \tfrac{336}{73})$
     - Nagel $X(8)$: reciprocal weights $(7, 6, 8) \to (7, 4)$
     - Orthocenter $X(4)$: weights $(70, 99, 55) \to (5, \tfrac{15}{4})$
     - $A$-Excenter $J_A$: exterior weights $(-14, 15, 13) \to (-1, 12)$
   - **3D Tetrahedron (`RATIONAL_TETRAHEDRON`)**: $A=(0,0,0), B=(12,0,0), C=(3,10,0), D=(4,3,9)$ (`6 * Volume = 1080`) with weights $(2,3,5,8)$.

3. **Narration Voice & Cue Choreography**:
   - Speak directly in Ceva's lucid Archimedean voice: first hang weights on vertices, let fulcrums settle on opposite sides, and let concurrency emerge instantaneously as equilibrium of the center of gravity.
   - Standard cues: `[bell:proposition]`, `[bell:construction]`, `[bell:theorem]`, `[bell:qed]`, and `[sfx:reveal]`, `[sfx:point]`, `[sfx:line]`, `[sfx:circle]`, `[sfx:match]`, `[sfx:qed]`.
