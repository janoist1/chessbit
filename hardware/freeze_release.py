#!/usr/bin/env python3
"""Freeze a chessbit board revision into an immutable release directory.

    python3 hardware/freeze_release.py --family node --version 2.0

A revision is frozen at the moment it is sent to a fab.  The freeze copies
the complete source -- board, schematic, generator scripts, gerbers, BOM,
CPL, renders, decision record -- into hardware/releases/<family>-v<version>/
and writes a MANIFEST.md carrying the SHA-256 of every file.

This repository is not under version control, so a frozen release directory
is the ONLY thing that ties a physical PCB to the source that produced it.
Hence: copy, never reference; write once, never edit.  The freeze refuses to
overwrite an existing release.

Runs on plain python3 -- it does not need KiCad's bundled interpreter.  It
does call `kicad-cli` for the DRC verdict if one is reachable, and records
"not run" rather than guessing when it is not.

See hardware/VERSIONS.md for the versioning rules this script enforces.
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from datetime import date

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

KICAD_CLI = os.environ.get(
    "KICAD_CLI", "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")

# Per family: the working directory, the stem of the board files, and the
# generator scripts that produce them.
FAMILIES = {
    "node": {
        "dir": "hardware/kicad/sensor-node",
        "stem": "sensor-node",
        "generators": ["hardware/generator/generate_node_pcb.py",
                       "hardware/generator/generate_node_sch.py"],
    },
    "strip": {
        "dir": "hardware/kicad/sensor-strip",
        "stem": "sensor-strip",
        "generators": ["hardware/generator/generate_strip_pcb.py",
                       "hardware/generator/generate_strip_sch.py"],
    },
}

VERSION_RE = re.compile(r"^\d+\.\d+$")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def board_facts(pcb_path):
    """Outline size, net count and pad count, parsed from the .kicad_pcb.

    Best effort by design: a parse failure reports "unknown" instead of a
    number, because a wrong number in a manifest is worse than a gap.
    """
    try:
        text = open(pcb_path, encoding="utf-8").read()
    except OSError:
        return {}

    facts = {}
    # A net's top-level declaration and every pad's reference to it share one
    # syntax -- (net <n> "<name>") -- so counting matches overcounts wildly
    # (45 instead of 7 on the node board).  Count DISTINCT (number, name)
    # pairs instead, dropping net 0, KiCad's unconnected pseudo-net.
    pairs = set(re.findall(r'\(net (\d+) "([^"]*)"\)', text))
    named = {(n, name) for n, name in pairs if n != "0"}
    facts["nets"] = str(len(named)) if pairs else "unknown"
    facts["net_names"] = ", ".join(sorted(name for n, name in named if name))

    pads = re.findall(r'\(pad "', text)
    facts["pads"] = str(len(pads)) if pads else "unknown"

    # Outline: every graphic segment that names Edge.Cuts.  Grab the two
    # coordinate pairs that precede the layer token in the same expression.
    xs, ys = [], []
    for seg in re.findall(
            r"\(gr_line[^()]*\(start ([-\d.]+) ([-\d.]+)\)"
            r"[^()]*\(end ([-\d.]+) ([-\d.]+)\)(.{0,400}?)\)\s*(?=\(gr_|\(zone|\(footprint|\(segment|$)",
            text, re.S):
        if "Edge.Cuts" not in seg[4]:
            continue
        xs += [float(seg[0]), float(seg[2])]
        ys += [float(seg[1]), float(seg[3])]
    if xs and ys:
        facts["outline"] = "%.2f x %.2f mm" % (max(xs) - min(xs),
                                               max(ys) - min(ys))
    else:
        facts["outline"] = "unknown"
    return facts


def silkscreen_versions(pcb_path, family):
    """Every 'chessbit <family> v...' string found on the board."""
    try:
        text = open(pcb_path, encoding="utf-8").read()
    except OSError:
        return []
    return re.findall(r"chessbit\s+%s\s+v[\d.]+" % re.escape(family), text)


def kicad_cli_version():
    try:
        out = subprocess.run([KICAD_CLI, "version"], capture_output=True,
                             text=True, timeout=60)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "not available"


def run_drc(pcb_path, out_path):
    """Return (verdict, report_written). Never raises."""
    try:
        res = subprocess.run(
            [KICAD_CLI, "pcb", "drc", "--severity-error",
             "--exit-code-violations", "-o", out_path, pcb_path],
            capture_output=True, text=True, timeout=900)
    except (OSError, subprocess.SubprocessError) as exc:
        return "not run (%s)" % exc.__class__.__name__, False
    wrote = os.path.exists(out_path)
    if res.returncode == 0:
        return "clean (no errors)", wrote
    if res.returncode == 5:
        return "VIOLATIONS", wrote
    return "not run (kicad-cli exit %d)" % res.returncode, wrote


def collect(fam_dir, stem):
    """Source files to copy, as (absolute source, name inside the release)."""
    items = []
    d = os.path.join(REPO, fam_dir)

    for ext in ("kicad_pcb", "kicad_sch", "kicad_pro"):
        p = os.path.join(d, "%s.%s" % (stem, ext))
        if os.path.exists(p):
            items.append((p, os.path.basename(p)))

    for name in sorted(os.listdir(d)):
        p = os.path.join(d, name)
        if not os.path.isfile(p):
            continue
        if name.endswith("-gerbers.zip") or name.endswith(".csv") \
                or name.startswith("render-"):
            items.append((p, name))

    gdir = os.path.join(d, "gerbers")
    if os.path.isdir(gdir):
        for name in sorted(os.listdir(gdir)):
            p = os.path.join(gdir, name)
            if os.path.isfile(p):
                items.append((p, os.path.join("gerbers", name)))

    return items


def main():
    ap = argparse.ArgumentParser(
        description="Freeze a board revision into an immutable release dir.")
    ap.add_argument("--family", required=True, choices=sorted(FAMILIES))
    ap.add_argument("--version", required=True,
                    help="MAJOR.MINOR, e.g. 2.0")
    ap.add_argument("--generator-cmd", default="",
                    help="the exact command line that produced the working "
                         "copy, recorded verbatim in the manifest")
    ap.add_argument("--note", default="",
                    help="one-line note stored in the manifest")
    ap.add_argument("--retroactive", action="store_true",
                    help="freeze a revision that was fabricated before this "
                         "scheme existed: records the silkscreen mismatch as "
                         "a warning instead of refusing")
    args = ap.parse_args()

    if not VERSION_RE.match(args.version):
        sys.exit("--version must be MAJOR.MINOR (e.g. 2.0), got %r"
                 % args.version)

    fam = FAMILIES[args.family]
    fam_dir, stem = fam["dir"], fam["stem"]
    pcb = os.path.join(REPO, fam_dir, "%s.kicad_pcb" % stem)
    if not os.path.exists(pcb):
        sys.exit("no working copy to freeze: %s" % pcb)

    rel_name = "%s-v%s" % (args.family, args.version)
    rel_dir = os.path.join(REPO, "hardware", "releases", rel_name)
    if os.path.exists(rel_dir):
        sys.exit("refusing to overwrite an existing release: %s\n"
                 "A frozen release is immutable -- bump the version instead."
                 % rel_dir)

    # --- gates ------------------------------------------------------------
    expected = "chessbit %s v%s" % (args.family, args.version)
    found = silkscreen_versions(pcb, args.family)
    silk_warning = ""
    if expected not in found:
        msg = ("silkscreen version mismatch: the board carries %s, "
               "expected %r" % (found or "no version string at all", expected))
        if not args.retroactive:
            sys.exit("%s\nFix the generator's silkscreen text, regenerate, "
                     "and freeze again -- or pass --retroactive if this "
                     "revision was fabricated before the scheme existed."
                     % msg)
        silk_warning = msg

    os.makedirs(rel_dir)
    drc_verdict, drc_wrote = run_drc(pcb, os.path.join(rel_dir, "drc.rpt"))
    if drc_verdict == "VIOLATIONS" and not args.retroactive:
        shutil.rmtree(rel_dir)
        sys.exit("DRC reports errors -- refusing to freeze. See the report "
                 "by running the DRC yourself; fix, regenerate, freeze again.")

    # --- copy -------------------------------------------------------------
    items = collect(fam_dir, stem)
    for src in fam["generators"] + ["hardware/bom.csv",
                                    "hardware/DECISIONS.md",
                                    "hardware/VERSIONS.md"]:
        p = os.path.join(REPO, src)
        if os.path.exists(p):
            items.append((p, os.path.basename(p)))

    copied = []
    for src, name in items:
        dst = os.path.join(rel_dir, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        copied.append((name, os.path.getsize(dst), sha256(dst)))

    facts = board_facts(pcb)

    # --- manifest ---------------------------------------------------------
    lines = [
        "# MANIFEST -- chessbit %s v%s" % (args.family, args.version),
        "",
        "Frozen %s by the hardware design session." % date.today().isoformat(),
        "",
        "This directory is **immutable**. It is the only link between a "
        "physical PCB of this revision and the source that produced it, "
        "because the repository is not under version control. Do not edit "
        "any file here; bump the version instead. See `../../VERSIONS.md`.",
        "",
    ]
    if silk_warning:
        lines += [
            "## WARNING -- retroactive freeze",
            "",
            "This revision was fabricated before the versioning scheme "
            "existed, so it is frozen retroactively and two guarantees do "
            "NOT hold for it:",
            "",
            "- %s. Boards of this revision cannot be identified by "
            "silkscreen alone at MINOR granularity." % silk_warning,
            "- Nothing proves the files here are byte-identical to what was "
            "uploaded to the fab. Treat the mapping from any order to this "
            "release as an assertion, not a fact.",
            "",
            "Every later revision is frozen before fabrication and carries "
            "neither caveat.",
            "",
        ]
    if args.note:
        lines += ["## Note", "", args.note, ""]

    lines += [
        "## Board",
        "",
        "| | |",
        "|---|---|",
        "| Family | %s |" % args.family,
        "| Version | v%s |" % args.version,
        "| Outline | %s |" % facts.get("outline", "unknown"),
        "| Nets | %s |" % facts.get("nets", "unknown"),
        "| Pads | %s |" % facts.get("pads", "unknown"),
        "| Silkscreen version strings found | %s |"
        % (", ".join(found) if found else "none"),
        "| DRC | %s |" % drc_verdict,
        "| kicad-cli | %s |" % kicad_cli_version().replace("\n", " "),
        "| Generator command | %s |"
        % ("`%s`" % args.generator_cmd if args.generator_cmd
           else "not recorded -- pass --generator-cmd next time"),
        "",
    ]
    if facts.get("net_names"):
        lines += ["Nets: %s" % facts["net_names"], ""]

    lines += ["## Files", "",
              "| File | Bytes | SHA-256 |", "|---|---|---|"]
    for name, size, digest in copied:
        lines.append("| `%s` | %d | `%s` |" % (name, size, digest))
    lines += ["",
              "Verify this release at any time with:",
              "",
              "```bash",
              "cd hardware/releases/%s && \\" % rel_name,
              "  shasum -a 256 -c <(awk -F'|' '/^\\| `/ "
              "{gsub(/[` ]/,\"\",$2); gsub(/[` ]/,\"\",$4); "
              "print $4\"  \"$2}' MANIFEST.md)",
              "```",
              ""]

    with open(os.path.join(rel_dir, "MANIFEST.md"), "w",
              encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("froze %s" % rel_dir)
    print("  %d files, DRC: %s, outline: %s"
          % (len(copied), drc_verdict, facts.get("outline", "unknown")))
    if silk_warning:
        print("  WARNING (retroactive): %s" % silk_warning)
    if not drc_wrote:
        print("  note: no DRC report written")
    print("  now add the order row to hardware/VERSIONS.md section 6")


if __name__ == "__main__":
    main()
