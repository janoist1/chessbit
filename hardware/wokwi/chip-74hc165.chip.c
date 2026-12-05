// Wokwi custom chip: 74HC165 8-bit parallel-in / serial-out shift register.
//
// Models one chessbit-node register so the real ESP32 firmware can clock a
// chain of these in the Wokwi simulator.  Behaviour matches the datasheet:
//
//   * /PL (parallel load) is level-sensitive and asynchronous: while it is
//     LOW the D0..D7 inputs are loaded into the register.
//   * On a CP rising edge, with /PL HIGH and /CE LOW, the register shifts
//     towards the MSB: Q7 <- Q6 ... Q1 <- Q0, Q0 <- DS.  The MSB (D7) is
//     therefore the first bit clocked out -- exactly what board_state's
//     square maps assume (chain-bit position 0 = a register's D7).
//   * Q7 always reflects the current MSB; Q7N is its complement.
//
// On a chessbit node only D7 carries the sensor; D0..D6 and /CE are wired
// to GND, so this chip works for both node and strip topologies unchanged.

#include "wokwi-api.h"
#include <stdlib.h>

typedef struct {
  pin_t pin_pl;   // /PL  parallel load (active low, level sensitive)
  pin_t pin_cp;   //  CP  shift clock
  pin_t pin_ce;   // /CE  clock enable (active low; grounded on board)
  pin_t pin_ds;   //  DS  serial data in (from next register's Q7)
  pin_t pin_q7;   //  Q7  serial data out
  pin_t pin_q7n;  // /Q7  complementary output
  pin_t pin_d[8]; //  D0..D7 parallel inputs
  uint8_t reg;    //  8-bit shift stage
} chip_state_t;

static void update_outputs(chip_state_t *chip) {
  uint32_t msb = (chip->reg >> 7) & 1;
  pin_write(chip->pin_q7, msb ? HIGH : LOW);
  pin_write(chip->pin_q7n, msb ? LOW : HIGH);
}

static void load(chip_state_t *chip) {
  uint8_t r = 0;
  for (int i = 0; i < 8; i++) {
    if (pin_read(chip->pin_d[i])) {
      r |= (1 << i);
    }
  }
  chip->reg = r;
  update_outputs(chip);
}

static void cp_rising(void *user_data, pin_t pin, uint32_t value) {
  chip_state_t *chip = (chip_state_t *)user_data;
  if (pin_read(chip->pin_pl) == LOW) return;   // load dominates the clock
  if (pin_read(chip->pin_ce) == HIGH) return;  // clocking disabled
  chip->reg = (chip->reg << 1) | (pin_read(chip->pin_ds) ? 1 : 0);
  update_outputs(chip);
}

static void pl_change(void *user_data, pin_t pin, uint32_t value) {
  chip_state_t *chip = (chip_state_t *)user_data;
  if (value == LOW) {
    load(chip);   // asynchronous parallel load while /PL is low
  }
}

void chip_init(void) {
  chip_state_t *chip = (chip_state_t *)malloc(sizeof(chip_state_t));
  chip->pin_pl = pin_init("PL", INPUT_PULLUP);
  chip->pin_cp = pin_init("CP", INPUT);
  chip->pin_ce = pin_init("CE", INPUT_PULLDOWN);
  chip->pin_ds = pin_init("DS", INPUT_PULLDOWN);
  chip->pin_q7 = pin_init("Q7", OUTPUT);
  chip->pin_q7n = pin_init("Q7N", OUTPUT_LOW);

  static const char *dnames[8] = {"D0", "D1", "D2", "D3",
                                  "D4", "D5", "D6", "D7"};
  // On a chessbit node D0..D6 are grounded (idle low); D7 is the sensor
  // line, idle high (no magnet) and pulled low by the button (magnet =
  // active-low).  Strip builds simply wire buttons to more of the D pins.
  for (int i = 0; i < 7; i++) {
    chip->pin_d[i] = pin_init(dnames[i], INPUT_PULLDOWN);
  }
  chip->pin_d[7] = pin_init(dnames[7], INPUT_PULLUP);
  chip->reg = 0;
  update_outputs(chip);

  const pin_watch_config_t cp_watch = {
      .edge = RISING, .pin_change = cp_rising, .user_data = chip};
  pin_watch(chip->pin_cp, &cp_watch);

  const pin_watch_config_t pl_watch = {
      .edge = BOTH, .pin_change = pl_change, .user_data = chip};
  pin_watch(chip->pin_pl, &pl_watch);
}
