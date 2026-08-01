/*
 * Copyright (c) 2026 Shaun M. Rowles
 * SPDX-License-Identifier: Apache-2.0
 *
 * tt_um_rowles_regime — a single-bit macro regime classifier in silicon.
 *
 * WHAT THIS CHIP DOES (for readers who have never seen hardware code):
 * A stream of 8-bit numbers arrives on the input pins — think of each
 * number as today's reading of some economic gauge. The chip keeps a
 * smoothed running average of that stream (an "exponential moving
 * average": old information fades, new information dominates), compares
 * the average against a programmable threshold, and answers exactly one
 * question on one wire: are we in the regime, or not?
 *
 * The hysteresis band keeps the answer honest: once the light turns on,
 * the average must fall clearly BELOW the threshold to turn it off, so
 * the output does not flicker when the data hovers near the line. This
 * is a macro regime call reduced to its smallest honest expression.
 *
 * NO multipliers, NO division, NO memory: the smoothing uses only
 * power-of-two shifts (a hardware right-shift by k is a divide by 2^k
 * that costs almost nothing), per the Tiny Tapeout gate budget.
 *
 * PORT MAP (Tiny Tapeout standard interface — verify names against the
 * shuttle template before integration; do not rename template ports):
 *   ui_in[7:0]  : data sample, OR config value when a load strobe is high
 *   uio_in[2:0] : smoothing constant k (shift amount, 1..7; 0 -> 1)
 *   uio_in[5]   : load PERSISTENCE register from ui_in (strobe, level)
 *   uio_in[6]   : load HYSTERESIS register from ui_in (strobe, level)
 *   uio_in[7]   : load THRESHOLD register from ui_in (strobe, level)
 *   uo_out[7]   : THE OUTPUT — regime bit (1 = in regime)
 *   uo_out[6:0] : current EMA value, top 7 bits (observability)
 *   uio_oe      : all uio pins driven as inputs (oe = 0)
 *
 * PERSISTENCE (the "sustained N periods" rule): the regime bit flips only
 * after the average has been beyond the line for N consecutive samples
 * (N programmable, default 1 = flip immediately). One noisy print never
 * changes the call — the same confirmation discipline used for regime
 * gates on the author's desk, in a counter.
 */

`default_nettype none

module tt_um_rowles_regime (
    input  wire [7:0] ui_in,    // dedicated inputs
    output wire [7:0] uo_out,   // dedicated outputs
    input  wire [7:0] uio_in,   // bidirectional: used as inputs here
    output wire [7:0] uio_out,  // bidirectional: outputs (unused, tied 0)
    output wire [7:0] uio_oe,   // bidirectional: output enables (0 = input)
    input  wire       ena,      // high when design is selected
    input  wire       clk,      // clock
    input  wire       rst_n     // active-low reset
);

  // ── configuration registers ────────────────────────────────────────────
  reg [7:0] threshold;   // regime line, in the same units as the input
  reg [7:0] hyst;        // half-width of the no-flicker band
  reg [7:0] persist_n;   // consecutive samples required before a flip
  reg [7:0] run_cnt;     // how many qualifying samples in a row so far

  // ── the accumulator ────────────────────────────────────────────────────
  // acc holds the EMA scaled up by 2^k so the fractional part is retained
  // between samples (otherwise a small k would round the update to zero
  // and the average would never move). 16 bits: 8 data + 8 headroom.
  reg  [15:0] acc;
  wire [2:0]  k_in  = uio_in[2:0];
  wire [3:0]  k     = (k_in == 3'd0) ? 4'd1 : {1'b0, k_in}; // k=0 means 1
  wire [15:0] ema_w = acc >> k;                       // shifted-down view
  wire [7:0]  ema   = (ema_w > 16'd255) ? 8'hFF : ema_w[7:0];  // saturate

  // one EMA step: acc += sample - (acc >> k). This IS the textbook
  // ema_next = ema + (sample - ema)/2^k, kept in integers.
  wire [15:0] acc_shifted = acc >> k;
  wire [16:0] acc_next    = {1'b0, acc} + {9'b0, ui_in} - {1'b0, acc_shifted};

  // ── the regime bit with hysteresis ────────────────────────────────────
  reg regime;
  wire [8:0] upper = {1'b0, threshold} + {1'b0, hyst};  // 9-bit: no overflow
  wire [8:0] lower = {1'b0, threshold} - {1'b0, hyst};  // 9-bit: no underflow trap
  wire       lower_ok = threshold >= hyst;               // clamp at zero

  // does the CURRENT average qualify toward a flip, in each direction?
  wire want_on  = !regime && ({1'b0, ema} > upper);
  wire want_off =  regime && (lower_ok ? ({1'b0, ema} < lower) : (ema == 8'd0));

  always @(posedge clk) begin
    if (!rst_n) begin
      threshold <= 8'd128;   // sensible mid-scale defaults out of reset
      hyst      <= 8'd8;
      persist_n <= 8'd1;     // default 1 = flip immediately (v1.0 behavior)
      run_cnt   <= 8'd0;
      acc       <= 16'd0;
      regime    <= 1'b0;
    end else if (ena) begin
      if (uio_in[7]) begin
        threshold <= ui_in;                 // config write: threshold
      end else if (uio_in[6]) begin
        hyst <= ui_in;                      // config write: hysteresis
      end else if (uio_in[5]) begin
        persist_n <= (ui_in == 8'd0) ? 8'd1 : ui_in;  // 0 means 1
        run_cnt   <= 8'd0;
      end else begin
        // normal operation: one sample per clock. The regime decision uses
        // the average as it stood BEFORE this sample (both updates land on
        // the same clock edge) — the reference model mirrors this exactly.
        acc <= acc_next[16] ? 16'hFFFF : acc_next[15:0];  // saturate up
        if (want_on || want_off) begin
          if (run_cnt + 8'd1 >= persist_n) begin
            regime  <= want_on;             // N consecutive: make the call
            run_cnt <= 8'd0;
          end else begin
            run_cnt <= run_cnt + 8'd1;      // qualifying, keep counting
          end
        end else begin
          run_cnt <= 8'd0;                  // streak broken: start over
        end
      end
    end
  end

  // ── outputs ────────────────────────────────────────────────────────────
  assign uo_out  = {regime, ema[7:1]};  // bit 7: the call. bits 6:0: the average.
  assign uio_out = 8'b0;                // all bidirectional pins unused as outputs
  assign uio_oe  = 8'b0;                // ... and configured as inputs

  // keep the linter quiet about intentionally unused input bits
  wire _unused = &{uio_in[5:3], 1'b0};

endmodule
