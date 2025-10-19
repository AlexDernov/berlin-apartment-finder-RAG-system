# scripts/parse_to_json.py
import json, pandas as pd
from pathlib import Path
from nlp_rules import load_canonical, parse_text

def to_priority_json(parsed):
    """
    Convert parsed dict to a list of dicts with keys:
    priority, parameter, value, operator
    """
    result = []
    priority = 1
    # Map parsed fields to parameters
    if parsed.get("district") is not None:
        result.append({
            "priority": priority,
            "parameter": "district",
            "value": parsed["district"],
            "operator": "=="
        })
        priority += 1
    if parsed.get("budget_eur") is not None:
        result.append({
            "priority": priority,
            "parameter": "price",
            "value": parsed["budget_eur"],
            "operator": "<="
        })
        priority += 1
    if parsed.get("mode") is not None:
        result.append({
            "priority": priority,
            "parameter": "mode",
            "value": parsed["mode"],
            "operator": "=="
        })
        priority += 1
    if parsed.get("travel_time_min") is not None:
        result.append({
            "priority": priority,
            "parameter": "travel_time_min",
            "value": parsed["travel_time_min"],
            "operator": "<="
        })
        priority += 1
    if parsed.get("lines"):
        result.append({
            "priority": priority,
            "parameter": "lines",
            "value": parsed["lines"],
            "operator": "in"
        })
        priority += 1
    # Add more mappings as needed
    return result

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
