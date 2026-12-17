"""RF1 timing contract. Kept identical in the four standalone task checkouts."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys


def header(path):
    if not path.is_file():
        raise ValueError(f"missing BOLD: {path}")
    n = int(subprocess.check_output(["fslnvols", str(path)]))
    tr = float(subprocess.check_output(["fslval", str(path), "pixdim4"]))
    return n, tr


def validate(raw, n, tr, read_header=header):
    """Compare the actual analysis image with the independent raw echo-2 time axis."""
    if not math.isfinite(tr) or tr <= 0 or n <= 0:
        raise ValueError(f"invalid BOLD timing: n={n}, TR={tr}")
    raw_n, raw_tr = read_header(raw)
    sidecar = raw.with_suffix("").with_suffix(".json")
    acquisition = json.loads(sidecar.read_text())["RepetitionTime"]
    if (type(acquisition) not in (float, int) or not math.isfinite(acquisition)
            or acquisition <= 0 or raw_tr <= 0 or n != raw_n
            or not math.isclose(tr, raw_tr, rel_tol=0, abs_tol=1e-5)
            or not math.isclose(tr, acquisition, rel_tol=0, abs_tol=1e-5)):
        raise ValueError(f"{raw.name}: BOLD n/TR={n}/{tr}, raw={raw_n}/{raw_tr}, "
                         f"BIDS RepetitionTime={acquisition} disagree")


def check_fsf(path, n, tr):
    text = path.read_text()
    for field, expected in (("tr", tr), ("npts", n)):
        values = re.findall(rf'^\s*set\s+fmri\({field}\)\s+"?([^"\s]+)"?\s*$', text, re.M)
        if len(values) != 1 or not math.isclose(float(values[0]), expected, rel_tol=0, abs_tol=1e-5):
            raise ValueError(f"{path}: {field}={values}, expected {expected}; do not reuse this design")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bold", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("--template", type=Path)
    parser.add_argument("--existing", type=Path)
    parser.add_argument("--seed-bold", type=Path)
    args = parser.parse_args()
    n, tr = header(args.bold)
    validate(args.raw, n, tr)
    if args.seed_bold and args.seed_bold != args.bold:
        validate(args.raw, *header(args.seed_bold))
    if args.template:
        text = args.template.read_text()
        for field, token in (("tr", "TR_INFO"), ("npts", "NVOLUMES")):
            values = re.findall(rf'^\s*set\s+fmri\({field}\)\s+"?([^"\s]+)"?\s*$', text, re.M)
            if values != [token]:
                raise ValueError(f"{args.template}: expected one {token} field")
    if args.existing and args.existing.exists():
        check_fsf(args.existing / "design.fsf", n, tr)
    print(f"{n} {tr:.6f}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"ERROR: L1 timing check: {exc}")
