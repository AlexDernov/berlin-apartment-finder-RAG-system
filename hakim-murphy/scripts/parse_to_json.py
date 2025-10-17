# scripts/parse_to_json.py
import json, pandas as pd
from pathlib import Path
from nlp_rules import load_canonical, parse_text

def main(input_csv: str, canon_csv: str, output_jsonl: str):
    _, idx = load_canonical(canon_csv)
    q = pd.read_csv(input_csv)
    Path(output_jsonl).parent.mkdir(parents=True, exist_ok=True)
    with open(output_jsonl, "w", encoding="utf-8") as f:
        for _, r in q.iterrows():
            parsed = parse_text(r["text"], idx)
            obj = {"query_id": int(r.get("query_id", _)), "text": r["text"], **parsed}
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    print(f"wrote {output_jsonl}")

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--input",  default="data/synthetic_queries_berlin.csv")
    ap.add_argument("--canon",  default="data/berlin_districts_canonical.csv")
    ap.add_argument("--output", default="data/outputs/parsed_queries.jsonl")
    args = ap.parse_args()
    main(args.input, args.canon, args.output)
