"""Check that a small lower-dimensional case cannot be falsely certified."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", type=Path, required=True)
    args = parser.parse_args()
    case = Path(__file__).with_name("reduced_face.ddt")

    # With s = v_A3 + v_A4 in [0, 2], the two possible endpoint
    # functions are 1/4 + 7*s/20 and 7/10 - s/4. Subtract the
    # second alternative's constant value 1/2 from each.
    values = [
        value - Fraction(1, 2)
        for s in (0, 2)
        for value in (Fraction(1, 4) + Fraction(7, 20) * s,
                      Fraction(7, 10) - Fraction(1, 4) * s)
    ]
    expected = {"min": min(values), "max": max(values)}
    findings = {}
    with tempfile.TemporaryDirectory() as directory:
        for method in ("cp", "odba", "bcm"):
            trace = Path(directory) / f"{method}.jsonl"
            process = subprocess.run(
                [str(args.solver.resolve(strict=True)), str(case), "--single",
                 "--sequential-directions", "--lp-backend=highs",
                 "--climb=guarded", f"--method={method}",
                 f"--diagnostics={trace}"],
                capture_output=True, text=True, timeout=15,
            )
            if method == "cp" and process.returncode != 0:
                records = [json.loads(line) for line in trace.read_text().splitlines()]
                failed = [r for r in records if r["event"] == "direction"
                          and r["attempted"] and r["certificate"] == "uncertified"]
                assert failed, (process.stdout, process.stderr)
                findings[method] = {"status": "uncertified",
                                    "reason": failed[0]["termination_flag"]}
                continue
            assert process.returncode == 0, (process.stdout, process.stderr)
            result, = [json.loads(line[len("RESULT "):])
                       for line in process.stdout.splitlines() if line.startswith("RESULT ")]
            assert result["status"] == "optimal", result
            for sense, optimum in expected.items():
                assert abs(result[sense] - float(optimum)) <= 1e-8, (method, sense, result[sense], optimum)
            findings[method] = {"status": "certified", **{sense: result[sense] for sense in expected}}
    print(json.dumps({"exact": {k: str(v) for k, v in expected.items()},
                      "profiles": findings}, indent=2))


if __name__ == "__main__":
    main()
