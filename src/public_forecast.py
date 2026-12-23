"""Publish next quarter's loan loss rates at US banks before the Fed does, then score them.

The stress model in the README was picked after its test years were seen. This gives it a
test it cannot have seen. Each run scores any quarter the Fed has released since the last
run and publishes the next one. A forecast that exists is never written again.

Run:  python src/public_forecast.py
"""
import io
import json
import subprocess
from datetime import datetime, timezone

import pandas as pd

from bank_losses import CHOSEN, FORM, OTHER_TYPES, projection
from stress_test import ROOT, fit_effects, label, load_economy, quarter

OUT = ROOT / "reports" / "public_forecasts"
TYPES = {"CORBLACBS": "business loans", **OTHER_TYPES}
BRIDGE = range(quarter("2025 Q1"), quarter("2025 Q4") + 1)  # quarters in both spread sources
RULES = {
    "model": "the model",
    "average_of_last_four": "average of the last four quarters",
    "last_quarter": "same as the last quarter",
}


def fred(series: str) -> pd.Series:
    """A public series from FRED, averaged by quarter."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd=1985-01-01"
    # FRED does not answer Python's own client, so curl does the download.
    ask = ["curl", "-sS", "--fail", "--retry", "3", "--max-time", "60", url]
    reply = subprocess.run(ask, capture_output=True, check=True).stdout
    table = pd.read_csv(io.BytesIO(reply), na_values=".")
    dates = pd.to_datetime(table["observation_date"])
    return table[series].groupby(dates.dt.year * 4 + dates.dt.quarter - 1).mean().dropna()


def extend(history: pd.DataFrame, jobless: pd.Series, bbb: pd.Series) -> pd.DataFrame:
    """The Fed's file, then newer quarters from FRED.

    FRED's BBB spread is measured a little differently, so it is moved by the average gap
    between the two in 2025.
    """
    gap = float((history["spread"] - bbb).reindex(BRIDGE).mean())
    newer = pd.DataFrame({"jobless": jobless, "spread": bbb + gap}).dropna()
    return pd.concat([history, newer[newer.index > history.index.max()]])


def forecast(rates: dict[str, pd.Series], economy: pd.DataFrame) -> dict[str, object]:
    """One quarter ahead for each loan type, from the last quarter the Fed has released."""
    start = min(int(r.index.max()) for r in rates.values())
    rows = {}
    for name, series in rates.items():
        known = series[series.index <= start]
        effects = fit_effects(known, economy, CHOSEN)
        rows[name] = {
            "model": round(float(projection(known, economy, FORM, start, 1)[0]), 2),
            "average_of_last_four": round(float(known.iloc[-4:].mean()), 2),
            "last_quarter": round(float(known.iloc[-1]), 2),
            "effects": {k: round(float(v), 4) for k, v in effects.items()},
        }
    used = economy.loc[start - 4:start].round(3)
    return {
        "quarter": label(start + 1),
        "last_released_quarter": label(start),
        "economy_used": {label(int(q)): row.to_dict() for q, row in used.iterrows()},
        "yearly_loss_rate_pct": rows,
    }


def score(published: dict[str, object], rates: dict[str, pd.Series]) -> dict[str, object] | None:
    """Distance from the first number the Fed released, or None if it is not out yet."""
    q = quarter(str(published["quarter"]))
    if any(q not in r.index for r in rates.values()):
        return None
    rows = {}
    for name, said in published["yearly_loss_rate_pct"].items():
        real = float(rates[name][q])
        rows[name] = {"real": real} | {f"{r}_miss": round(abs(said[r] - real), 2) for r in RULES}
    average = {r: round(sum(v[f"{r}_miss"] for v in rows.values()) / len(rows), 3) for r in RULES}
    return {"quarter": published["quarter"], "average_miss_points": average, "by_type": rows}


def page(forecasts: list[dict], scores: dict[str, dict]) -> str:
    """The record as a page people can read."""
    out = [
        "# Loan losses at US banks, forecast before the Fed publishes them", "",
        "Share of loans written off, percent a year. A forecast is never changed after it is",
        "published, and the commit date shows when that was.", "",
        f"Scored so far: {len(scores)} of {len(forecasts)}.", "",
    ]
    for f in reversed(forecasts):
        done = scores.get(f["quarter"])
        out += [f"## {f['quarter']}", "", f"Published {f['published_utc'][:10]}.", "",
                "| Loans | " + " | ".join(["Model", "Average of last four", "Last quarter", "Real"]) + " |",
                "|---|---|---|---|---|"]
        for name, said in f["yearly_loss_rate_pct"].items():
            real = f"{done['by_type'][name]['real']:.2f}" if done else "not out yet"
            out.append(f"| {name.capitalize()} | " + " | ".join(f"{said[r]:.2f}" for r in RULES) + f" | {real} |")
        if done:
            missed = ", ".join(f"{RULES[r]} {v:.3f}" for r, v in done["average_miss_points"].items())
            out += ["", f"Average miss in points: {missed}."]
        out.append("")
    return "\n".join(out)


def write(path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rates = {name: fred(series) for series, name in TYPES.items()}
    economy = extend(load_economy("Historic_Domestic"), fred("UNRATE"), fred("BAMLC0A4CBBB"))
    for path in sorted(OUT.glob("forecast_*.json")):
        target = path.with_name(path.name.replace("forecast_", "score_"))
        result = None if target.exists() else score(json.loads(path.read_text(encoding="utf-8")), rates)
        if result:
            write(target, result)
            print("scored", result["quarter"], result["average_miss_points"])
    new = forecast(rates, economy)
    path = OUT / f"forecast_{str(new['quarter']).replace(' ', '_')}.json"
    if path.exists():
        print(new["quarter"], "is already published")
    else:
        write(path, {"published_utc": datetime.now(timezone.utc).isoformat(timespec="minutes")} | new)
        print("published", new["quarter"])
    forecasts = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(OUT.glob("forecast_*.json"))]
    scores = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(OUT.glob("score_*.json"))]
    text = page(forecasts, {s["quarter"]: s for s in scores})
    (OUT / "README.md").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
