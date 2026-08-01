# BUILDLOG — tt_um_rowles_regime

## 2026-08-01 — session 1 (staging, pre-repo)
- Spec R2 adopted (R1 discarded per its own header). Shuttle TTSKY26c, internal deadline Aug 31.
- **Dead end #1:** no `gh` CLI on the build laptop and no ambient GitHub credentials; probing template repo names over git ls-remote hung (network). Resolution: staged the design template-independently; repo creation moved to the owner's two-click template flow (better than fork anyway — Actions enabled by default).
- Wrote RTL (`src/project.v`): 16-bit accumulator EMA (acc += x − acc>>k), k from uio[2:0], config strobes uio[7]/uio[6] for threshold/hysteresis, regime bit + EMA[7:1] on uo_out. Commented for HDL-newcomers per spec.
- Wrote bit-exact Python reference (`test/reference_model.py`) and cocotb suite (`test/test_project.py`): reset, convergence, both-direction crossing, no-flicker hover, saturation both rails, all 8 smoothing constants, 1,000-cycle random soak against the reference.
- Design decision: saturating EMA view + 9-bit comparison margins so threshold+hyst>255 and threshold<hyst cannot overflow/trap.
- Hours: ~1.5. Dollars: $0 (H1 purchase pending, owner).
- BLOCKED ON: H1 (purchase), repo creation + H3 (owner), then template-green gate before any original RTL goes in.
