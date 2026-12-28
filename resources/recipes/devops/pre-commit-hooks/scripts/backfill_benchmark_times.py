import json
import statistics

from lab_common import RESULTS, SCRATCH


def hyperfine_times(manager, count):
    path = SCRATCH / f"hyperfine-{manager}-{count}.json"
    if not path.exists():
        raise FileNotFoundError(f"missing raw hyperfine export: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    measurements = payload["results"][0]["measurements"]
    return [measurement["time_wall_clock"]["value"] for measurement in measurements]


def main():
    path = RESULTS / "benchmark.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    mismatches = []
    for row in payload["rows"]:
        times = hyperfine_times(row["manager"], row["files"])
        median = statistics.median(times)
        if abs(median - row["medianSeconds"]) > 0.00001:
            mismatches.append((row["manager"], row["files"], row["medianSeconds"], median))
        row["times"] = [round(value, 6) for value in times]
        row["runs"] = len(times)
    if mismatches:
        raise RuntimeError(f"stored medians do not match raw hyperfine exports: {mismatches}")
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"backfilled={len(payload['rows'])}")


if __name__ == "__main__":
    main()
