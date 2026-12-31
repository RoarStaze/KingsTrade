"""Offline aggregate price identity audit; an inferred match is not a listing ID."""
import math
from statistics import median


def infer_market(aggregates, marks):
    """Compare strictly unique hourly rows with explicit same-source BTC marks."""
    if len(marks) != 24 or any(not math.isfinite(p) or p <= 0 for p in marks.values()):
        return {"status": "AMBIGUOUS_OR_UNAVAILABLE", "hits": []}
    hits = []
    for market_id, rows in sorted(aggregates.items()):
        if len(rows) < 20:
            continue
        hours = [h for h, _, _ in rows]
        if len(set(hours)) != len(hours) or any(
            h not in marks or not math.isfinite(p) or p <= 0 or n <= 0
            for h, p, n in rows
        ):
            continue
        ratios = [p / marks[h] for h, p, _ in rows]
        for k in range(9):
            errors = [abs(r / (10 ** k) - 1) for r in ratios]
            matched = sum(e <= .01 for e in errors)
            if matched >= 20 and median(errors) <= .005:
                hits.append(dict(market_id=market_id, scale_power=k,
                                 matched_hours=matched, available_hours=len(rows),
                                 median_rel_error=median(errors), max_rel_error=max(errors)))
    return {"status": "UNIQUE_INFERRED_MATCH" if len(hits) == 1
            else "AMBIGUOUS_OR_UNAVAILABLE", "hits": hits}
