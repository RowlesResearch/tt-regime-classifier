"""Bit-exact Python reference model for tt_um_rowles_regime.

The cocotb testbench checks the RTL against THIS, cycle for cycle.
Every operation below mirrors the Verilog integer arithmetic exactly:
16-bit accumulator, right-shift smoothing, saturation, hysteresis.
"""


class RegimeRef:
    def __init__(self):
        self.reset()

    def reset(self):
        self.threshold = 128
        self.hyst = 8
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
        """One rising clock edge with ena=1. Returns uo_out."""
        if uio & 0x80:                      # load threshold
            self.threshold = ui & 0xFF
        elif uio & 0x40:                    # load hysteresis
            self.hyst = ui & 0xFF
        else:
            k = self._k(uio)
            acc_next = self.acc + (ui & 0xFF) - (self.acc >> k)
            self.acc = 0xFFFF if acc_next > 0xFFFF else max(0, acc_next)
            e = self.ema(uio)
            upper = self.threshold + self.hyst
            if not self.regime and e > upper:
                self.regime = 1
            elif self.regime:
                if self.threshold >= self.hyst:
                    if e < self.threshold - self.hyst:
                        self.regime = 0
                elif e == 0:
                    self.regime = 0
        return self.out(uio)

    def out(self, uio):
        e = self.ema(uio)
        return ((self.regime & 1) << 7) | (e >> 1)
