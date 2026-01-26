# make_sample.py
import json
import os
import pandas as pd

# Import YOUR conversion function
from src.database.schema_converter import convert_to_document

# ── Settings ────────────────────────────────────────────────────────────────
INPUT_FILE = "data/raw/new_data_sample.csv"          # folder where the csv is located
OUTPUT_FILE = "data/processed/new_sample_listings.json"  # # where to save result  
SAMPLE_SIZE = 100                                    # how many rows to take
RANDOM_SEED = 42                                     # for reproducible results

# ── Main work ───────────────────────────────────────────────────────────────
print(f"Reading {INPUT_FILE} ...")
df = pd.read_csv(INPUT_FILE)

print(f"Original rows: {len(df):,}")

# Optional: take random sample (recommended for testing)
if SAMPLE_SIZE and SAMPLE_SIZE < len(df):
    df = df.sample(n=SAMPLE_SIZE, random_state=RANDOM_SEED)
    print(f"Sampled down to {len(df)} rows")

# Convert rows → documents
print("Converting rows to nested documents...")
rows = df.to_dict(orient="records")
documents = [convert_to_document(row) for row in rows]

# Create output folder if missing
os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

# Save
print(f"Saving {len(documents)} documents ...")
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(
        documents,
        f,
        indent=2,
        ensure_ascii=False,     # keeps äöüß readable
        default=str             # safety for weird values
    )

print("Done!")
print(f"→ Output file: {os.path.abspath(OUTPUT_FILE)}")
print(f"First document id: {documents[0].get('id', '—') if documents else '—'}")