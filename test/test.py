"""cocotb testbench for tt_um_rowles_regime — checks RTL against the
bit-exact Python reference (reference_model.RegimeRef).

Coverage (per SPEC-TAPE-2026-08-TT-R2 §C11):
  - reset behavior
  - EMA convergence against the reference model
  - threshold crossing in both directions
  - hysteresis band correctness (no flicker inside the band)
  - saturation at input extremes
  - behavior at every selectable smoothing constant (k = 0..7)

NOTE: run at RTL first, then gate-level after synthesis. Nothing here
depends on clock speed (spec: design for correctness at low frequency).
"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, Timer

from reference_model import RegimeRef


async def start(dut):
    clock = Clock(dut.clk, 20, units="us")   # slow, per shared-die guidance
    cocotb.start_soon(clock.start())
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 1)
    ref = RegimeRef()
    return ref


async def step_and_check(dut, ref, ui, uio, msg=""):
    dut.ui_in.value = ui
    dut.uio_in.value = uio
    await ClockCycles(dut.clk, 1)
    await Timer(1, units="us")   # settle past the edge (period is 20 us):
    # reading exactly at the rising edge races the flip-flop updates and
    # captures pre-edge values (observed identically in RTL and GL runs)
    expected = ref.step(ui, uio)
    got = int(dut.uo_out.value)
    assert got == expected, (
        f"{msg}: uo_out={got:#04x} expected={expected:#04x} "
        f"(ui={ui} uio={uio:#04x} acc={ref.acc} regime={ref.regime})")


@cocotb.test()
async def test_reset(dut):
    ref = await start(dut)
    assert int(dut.uo_out.value) == 0, "outputs must be zero out of reset"
    assert int(dut.uio_oe.value) == 0, "all bidir pins must be inputs"


@cocotb.test()
async def test_ema_convergence(dut):
    ref = await start(dut)
    for i in range(400):                     # constant input -> EMA converges
        await step_and_check(dut, ref, 200, 0x03, f"converge[{i}]")
    assert ref.ema(0x03) in (199, 200), "EMA should converge to the input"


@cocotb.test()
async def test_threshold_crossing_both_directions(dut):
    ref = await start(dut)
    # configure: threshold 100, hysteresis 10
    await step_and_check(dut, ref, 100, 0x80, "load threshold")
    await step_and_check(dut, ref, 10, 0x40, "load hyst")
    for i in range(300):                     # drive up -> regime ON
        await step_and_check(dut, ref, 250, 0x02, f"up[{i}]")
    assert ref.regime == 1, "regime should have turned on"
    for i in range(300):                     # drive down -> regime OFF
        await step_and_check(dut, ref, 5, 0x02, f"down[{i}]")
    assert ref.regime == 0, "regime should have turned off"


@cocotb.test()
async def test_hysteresis_no_flicker(dut):
    ref = await start(dut)
    await step_and_check(dut, ref, 100, 0x80, "load threshold")
    await step_and_check(dut, ref, 20, 0x40, "load wide hyst")
    for i in range(300):
        await step_and_check(dut, ref, 200, 0x01, f"arm[{i}]")
    state = ref.regime
    for i in range(200):                     # hover INSIDE the band
        await step_and_check(dut, ref, 100 + (5 if i % 2 else -5), 0x01,
                             f"hover[{i}]")
        assert ref.regime == state, "no flicker inside the hysteresis band"


@cocotb.test()
async def test_saturation_extremes(dut):
    ref = await start(dut)
    for i in range(600):
        await step_and_check(dut, ref, 255, 0x01, f"sat_hi[{i}]")
    for i in range(600):
        await step_and_check(dut, ref, 0, 0x01, f"sat_lo[{i}]")
    assert ref.ema(0x01) == 0, "EMA must decay to zero"


@cocotb.test()
async def test_all_smoothing_constants(dut):
    for k in range(8):
        ref = await start(dut)               # fresh reset per k
        for i in range(120):
            await step_and_check(dut, ref, 180, k, f"k={k}[{i}]")


@cocotb.test()
async def test_persistence_requires_n_consecutive(dut):
    ref = await start(dut)
    await step_and_check(dut, ref, 100, 0x80, "load threshold")
    await step_and_check(dut, ref, 10, 0x40, "load hyst")
    await step_and_check(dut, ref, 8, 0x20, "load persist N=8")
    # drive the EMA up; the reference tracks exactly when the 8-sample
    # streak completes and the RTL must agree cycle-for-cycle (an early
    # or late flip diverges from the reference and fails the check)
    flipped_at = None
    for i in range(400):
        await step_and_check(dut, ref, 250, 0x02, f"persist_up[{i}]")
        if flipped_at is None and ref.regime == 1:
            flipped_at = i
    assert flipped_at is not None, "regime should eventually flip on"
    # streak-reset: with N unreachable and intermittent qualification the
    # counter must reset on every non-qualifying sample, mirrored exactly
    await step_and_check(dut, ref, 200, 0x20, "re-arm persist N=200")
    for i in range(150):
        await step_and_check(dut, ref, 250 if i % 3 else 0, 0x02, f"choppy[{i}]")


@cocotb.test()
async def test_persistence_default_is_immediate(dut):
    ref = await start(dut)
    assert ref.persist_n == 1, "reset default must be v1.0-compatible"
    await step_and_check(dut, ref, 100, 0x80, "load threshold")
    await step_and_check(dut, ref, 10, 0x40, "load hyst")
    for i in range(300):
        await step_and_check(dut, ref, 250, 0x02, f"immediate[{i}]")
    assert ref.regime == 1


@cocotb.test()
async def test_random_soak(dut):
    ref = await start(dut)
    rng = random.Random(2026)
    for i in range(1000):
        ui = rng.randrange(256)
        uio = rng.choice([0x00, 0x01, 0x03, 0x05, 0x07])
        await step_and_check(dut, ref, ui, uio, f"soak[{i}]")
