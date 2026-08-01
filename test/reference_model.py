"""Bit-exact Python reference model for tt_um_rowles_regime (v1.1).

The cocotb testbench checks the RTL against THIS, cycle for cycle.

TIMING SEMANTICS (matches the RTL exactly): on each clock edge, the
regime/persistence decision is made on the average as it stood BEFORE
the incoming sample, while the accumulator absorbs the sample on the
same edge (Verilog non-blocking assignments). The outputs observed
after the edge therefore show the NEW average alongside a regime bit
decided on the OLD one.
"""


class RegimeRef:
    def __init__(self):
        self.reset()

    def reset(self):
        self.threshold = 128
        self.hyst = 8
        self.persist_n = 1
        self.run_cnt = 0
        self.acc = 0
        self.regime = 0

    @staticmethod
    def _k(uio):
        k = uio & 0x7
        return 1 if k == 0 else k

    def ema(self, uio):
        # matches RTL exactly: ema = min(acc >> k, 255)
        v = self.acc >> self._k(uio)
        return 0xFF if v > 0xFF else v

    def step(self, ui, uio):
        """One rising clock edge with ena=1. Returns uo_out (post-edge)."""
        ui &= 0xFF
        if uio & 0x80:                      # load threshold
            self.threshold = ui
        elif uio & 0x40:                    # load hysteresis
            self.hyst = ui
        elif uio & 0x20:                    # load persistence (0 -> 1)
            self.persist_n = 1 if ui == 0 else ui
            self.run_cnt = 0
        else:
            # decision on the PRE-update average (same-edge semantics)
            e_old = self.ema(uio)
            upper = self.threshold + self.hyst
            want_on = (not self.regime) and e_old > upper
            if self.regime:
                if self.threshold >= self.hyst:
                    want_off = e_old < self.threshold - self.hyst
                else:
                    want_off = e_old == 0
            else:
                want_off = False

            # accumulator absorbs the sample on the same edge
            k = self._k(uio)
            acc_next = self.acc + ui - (self.acc >> k)
            self.acc = 0xFFFF if acc_next > 0xFFFF else max(0, acc_next)

            # persistence counter
            if want_on or want_off:
                if self.run_cnt + 1 >= self.persist_n:
                    self.regime = 1 if want_on else 0
                    self.run_cnt = 0
                else:
                    self.run_cnt += 1
            else:
                self.run_cnt = 0
        return self.out(uio)

    def out(self, uio):
        e = self.ema(uio)
        return ((self.regime & 1) << 7) | (e >> 1)
