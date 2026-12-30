"""Correct reference implementation of the public synthetic benchmark."""
import math

def merge_intervals(intervals):
    result = []
    for start, end in sorted(intervals):
        if result and start <= result[-1][1]:
            result[-1][1] = max(result[-1][1], end)
        else:
            result.append([start, end])
    return result

def deduplicate(records):
    seen, result = set(), []
    for record in records:
        identity = record.get("id")
        if identity and identity not in seen:
            seen.add(identity)
            result.append(record)
    return result

def percentile(samples, p):
    if not samples:
        return None
    return sorted(samples)[math.ceil(p * len(samples) / 100) - 1]
