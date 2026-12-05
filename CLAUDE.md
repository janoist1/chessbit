# chessbit — working conventions

## Language policy

**The repository is English-only.** This covers code, identifiers, comments,
docstrings, commit messages, PR descriptions, every document under `docs/` and
`hardware/`, the README, CLI output, log lines and firmware strings. Nothing tracked by
git is written in Hungarian.

Hungarian stays in the chat between the maintainer and the assistant. It never lands in
a tracked file.

Hungarian teaching and explainer documents written for the maintainer live in
`docs/learning-hu/`, which is gitignored. New ones go there and nowhere else — do not
put them under `docs/` proper, and do not translate them unless asked.

Style: American English, concise engineering register. Terminology follows the existing
documents (PCB, square, piece, Hall switch, shift register, chain, decoupling
capacitor, pull-down, occupancy, move detection, square mapping).

## Build and verification

Everything runs from the Makefile: `make` lists the targets, `make all` is the full
gate (PCB generation + DRC + ERC + netlist match + unit tests + simulation + status).
`make test` runs the firmware unit tests on CPython, `make sim` plays a game through the
real firmware logic without hardware.

## Licensing

Noncommercial use is free; commercial use needs written permission. Software is under
the PolyForm Noncommercial License 1.0.0, hardware and documentation under CC BY-NC-SA
4.0. See `LICENSE`. Keep new files inside that split, and do not add code under a
license that contradicts it.
