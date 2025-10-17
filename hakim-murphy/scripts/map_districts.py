# scripts/map_districts.py
import pandas as pd
from pathlib import Path
from nlp_rules import load_canonical, match_district, _norm

def main(input_csv: str, canon_csv: str, output_csv: str):
    _, idx = load_canonical(canon_csv)
    df = pd.read_csv(input_csv)
    res = df["text"].apply(lambda t: match_district(t, idx))
    df["district_id"] = res.apply(lambda m: m.get("district_id") if isinstance(m, dict) else "")
    df["district"]    = res.apply(lambda m: m.get("district") if isinstance(m, dict) else "")
    Path(output_csv).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_csv, index=False)
    print(f"wrote {output_csv}")

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--input",  default="data/synthetic_queries_berlin.csv")
    ap.add_argument("--canon",  default="data/berlin_districts_canonical.csv")
    ap.add_argument("--output", default="data/outputs/query_district_matches.csv")
    args = ap.parse_args()
    main(args.input, args.canon, args.output)
