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
from cocotb.triggers import ClockCycles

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
async def test_random_soak(dut):
    ref = await start(dut)
    rng = random.Random(2026)
    for i in range(1000):
        ui = rng.randrange(256)
        uio = rng.choice([0x00, 0x01, 0x03, 0x05, 0x07])
        await step_and_check(dut, ref, ui, uio, f"soak[{i}]")
