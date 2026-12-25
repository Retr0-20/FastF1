# scripts/build_prediction_ledger.py
# Scores each weekend's quali prediction against the actual qualifying result.

import config
import f1_utils
import pandas as pd

LEDGER_PATH = config.PROJECT_ROOT / "data" / "ledger" / "quali_prediction_ledger.csv"


def lap_string_to_seconds(lap):
    """'1:23.456' -> 83.456. Used for archive predictions that only have formatted laps."""
    if pd.isna(lap):
        return None
    minutes, seconds = lap.split(":")
    return int(minutes) * 60 + float(seconds)


def find_prediction(folder):
    """Predictions live in data/predictions/ now, but older weekends were saved in the processed folder."""
    candidates = [
        config.PROJECT_ROOT / "data" / "predictions" / folder.name / "quali_prediction.csv",
        folder / "predicted_qualifying_results.csv",
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def score_weekend(pred_path, qual_path):
    pred = pd.read_csv(pred_path)
    qual = pd.read_csv(qual_path)

    # Position is a string in Q_results ("1", "R" for no time), so coerce it
    qual["actual"] = pd.to_numeric(qual["Position"], errors="coerce")
    pred["predicted"] = pd.to_numeric(pred["predicted_quali_position"], errors="coerce")

    m = pred.merge(qual[["Driver", "actual"]], on="Driver", how="inner")
    m = m.dropna(subset=["predicted", "actual"])
    m["error"] = m["predicted"] - m["actual"]

    # Baseline: how well does just ranking by FP3 pace do? Archive files only have the formatted lap.
    if "best_FP3_lap_seconds" in pred:
        fp3_time = pred.loc[m.index, "best_FP3_lap_seconds"]
    else:
        fp3_time = m["best_FP3_lap"].apply(lap_string_to_seconds)
    baseline_mae = (fp3_time.rank(method="min") - m["actual"]).abs().mean()

    return {
        "n_drivers": len(m),
        "mae": m["error"].abs().mean(),
        "spearman": m["predicted"].corr(m["actual"], method="spearman"),
        "exact_hits": (m["error"] == 0).sum(),
        "top3_hits": len(set(m.nsmallest(3, "predicted")["Driver"]) & set(m.nsmallest(3, "actual")["Driver"])),
        "pole_correct": m.loc[m["predicted"].idxmin(), "actual"] == 1,
        "baseline_mae": baseline_mae,
    }


rows = []
for folder in f1_utils.get_weekend_folders(config.YEAR):
    pred_path = find_prediction(folder)
    qual_path = folder / "Q_results.csv"
    if not qual_path.exists():
        qual_path = None

    if pred_path is None or qual_path is None:
        # reason column doubles as the to-do list for tidying up folders
        rows.append({
            "weekend": folder.name,
            "status": "skipped",
            "reason": "no prediction" if pred_path is None else "no Q_results",
        })
        continue

    rows.append({"weekend": folder.name, "status": "scored", **score_weekend(pred_path, qual_path)})

ledger = pd.DataFrame(rows)
LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
ledger.to_csv(LEDGER_PATH, index=False)

print(ledger.to_string(index=False))

scored = ledger[ledger["status"] == "scored"]
print(f"\nAvg MAE {scored['mae'].mean():.2f} vs baseline {scored['baseline_mae'].mean():.2f} over {len(scored)} weekends")