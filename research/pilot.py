"""Local six-answer pilot. Print aggregate statistics only."""
import csv
import json
import sys
import numpy as np
from experiments.aggregation import weights

FIELDS = ["participant_code", "consent", "source", "reviewer_a", "reviewer_b"] + [
    f"{field}_{i}" for field in ("prediction", "quality") for i in range(1, 7)]


def evaluate(stream):
    rows = csv.reader(stream)
    if next(rows, None) != FIELDS:
        raise ValueError("Use the exact pilot.template.csv header")
    seen = set()
    results = []
    for line, row in enumerate(rows, 2):
        if len(row) != len(FIELDS) or row[1:3] != ["yes", "recorded"]:
            raise ValueError(f"Row {line}: require complete, consented recorded interviews")
        code = row[0].strip().casefold()
        if not code or code in seen:
            raise ValueError(f"Row {line}: missing or repeated participant code")
        seen.add(code)
        try:
            values = np.array(row[3:], dtype=float)
        except ValueError:
            raise ValueError(f"Row {line}: expected numbers") from None
        if not (np.isfinite(values).all() and (values[:8] >= 1).all()
                and (values[:8] <= 5).all() and (values[8:] >= 0).all()
                and (values[8:] <= 1).all()):
            raise ValueError(f"Row {line}: ratings must be 1-5 and quality 0-1")
        a, b = values[:2]
        target = (a+b)/2
        p = values[2:8]
        w, fallback = weights(values[8:], np.zeros(6), 0)
        results.append([(p.mean()-target)**2, (p@w-target)**2, abs(a-b), int(fallback)])
    if not results:
        raise ValueError("No interviews supplied. Validation pending.")
    equal, adjusted, gap, fallback = np.array(results).T
    return dict(interviews=len(results), equal_mse=float(equal.mean()),
                quality_only_mse=float(adjusted.mean()),
                mse_change=float((adjusted-equal).mean()),
                mean_absolute_reviewer_gap=float(gap.mean()),
                equal_fallback_count=int(fallback.sum()),
                scope="Local pilot only. Source and consent are self-declared.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python pilot.py dataset/private/pilot.csv")
    try:
        with open(sys.argv[1], encoding="utf-8-sig", newline="") as stream:
            print(json.dumps(evaluate(stream), indent=2, allow_nan=False))
    except (ValueError, OSError, csv.Error) as exc:
        sys.exit(str(exc))
