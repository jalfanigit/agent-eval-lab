"""Deliberately flawed baseline: useful only to demonstrate test discrimination."""
def merge_intervals(intervals):
    result = []
    for start, end in intervals: # assumes sorted input
        if result and start < result[-1][1]: # misses touching intervals
            result[-1][1] = end # truncates contained interval
        else:
            result.append([start, end])
    return result

def deduplicate(records):
    result = {}
    for record in records:
        result[record["id"].lower()] = record # last wins, case ignored, missing IDs fail
    return list(result.values())

def percentile(samples, p):
    return sorted(samples)[int((len(samples)-1)*p/100)] # empty error, wrong nearest-rank
