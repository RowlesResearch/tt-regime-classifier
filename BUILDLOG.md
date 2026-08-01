# BUILDLOG — tt_um_rowles_regime

## 2026-08-01 — session 1 (staging, pre-repo)
- Spec R2 adopted (R1 discarded per its own header). Shuttle TTSKY26c, internal deadline Aug 31.
- **Dead end #1:** no `gh` CLI on the build laptop and no ambient GitHub credentials; probing template repo names over git ls-remote hung (network). Resolution: staged the design template-independently; repo creation moved to the owner's two-click template flow (better than fork anyway — Actions enabled by default).
- Wrote RTL (`src/project.v`): 16-bit accumulator EMA (acc += x − acc>>k), k from uio[2:0], config strobes uio[7]/uio[6] for threshold/hysteresis, regime bit + EMA[7:1] on uo_out. Commented for HDL-newcomers per spec.
- Wrote bit-exact Python reference (`test/reference_model.py`) and cocotb suite (`test/test_project.py`): reset, convergence, both-direction crossing, no-flicker hover, saturation both rails, all 8 smoothing constants, 1,000-cycle random soak against the reference.
- Design decision: saturating EMA view + 9-bit comparison margins so threshold+hyst>255 and threshold<hyst cannot overflow/trap.
- Hours: ~1.5. Dollars: $0 (H1 purchase pending, owner).
- BLOCKED ON: H1 (purchase), repo creation + H3 (owner), then template-green gate before any original RTL goes in.

## 2026-08-01 — session 2 (repo live, gate passed, v1.1)
- Account saga resolved (new GitHub account, renamed RowlesResearch pre-creation so no legacy name reaches the datasheet). gh installed from release zip (winget absent); device-flow auth.
- Repo created FROM template via API (not fork) — Actions auto-enabled; Pages set to workflow via API. H2/H3 required zero clicks.
- Template gate: metadata-only commit → full LibreLane GDS build GREEN in 7m49s on the unmodified example. Toolchain proven before any original RTL (spec Phase A gate).
- v1.0 design push: docs green; test + GL FAILED — two real findings:
  - **Dead end #2:** testbench read uo_out exactly at the rising edge and raced the flip-flop updates (DUT showed pre-edge values identically at RTL and GL — the tell that it wasn't a logic bug). Fix: settle 1 us past the edge before reading.
  - **Dead end #3:** reference model decided the regime on the post-update average; the RTL decides on the pre-update average with both updates landing on the same edge. Rewrote the model to the RTL's exact same-edge semantics.
- v1.1: added the persistence counter (N-consecutive confirmation, uio[5] strobe, default 1 = v1.0-compatible) + two new cocotb tests. The "sustained N periods" rule is the desk's own confirmation discipline in an 8-bit counter.
- Hours: ~2. Dollars: $0 (tile purchase pending, owner).

## 2026-08-01 — SUBMITTED
- Shuttle TTSKY26c (SKY130). Submission created in the Tiny Tapeout app by owner; confirmation email received at 18:10 UTC-5 ("Your project submission to Tiny Tapeout SKY 26c: Single-Bit Macro Regime Classifier").
- Submitted repo state: commit 289c4c9 (v1.1 + byline + artifact cleanup). 777 cells, 37% utilization.
- Purchase: 2 tiles + 2 demo boards (owner, receipts to CPA/OBA file).
- Chips expected ~2027-03-27; delivery est. ~2027-05-12. Shipping-address email watch armed (HUGINN LANE_GH).

## 2026-08-01 — SUBMITTED
- Shuttle TTSKY26c (SKY130). Submission created by owner; confirmation received 18:11 ("The Fed Model (F1/F2)").
- Submitted repo state: commit cd6fb93. 494 cells, ~13% utilization.
- Two decades after the rule was written, it has a tape-out date.
