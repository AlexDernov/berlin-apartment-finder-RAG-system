# Apartment & District Data Preprocessing Pipeline for RAG Knowledge Base
## 1. Overview

This pipeline prepares apartment and district data for **RAG (Retrieval-Augmented Generation)** use.
It performs the following steps:

1. Loads apartment and district label data from a PostgreSQL database.
2. Cleans and standardizes apartment attributes.
3. Aggregates district-level semantic labels.
4. Generates **RAG-ready text chunks** with structured metadata.
5. Performs data quality and integrity checks.
6. Persists the generated chunks for downstream embedding and retrieval.

## 2. Database Connection

- Database credentials and schema names are loaded from a `.env` file.
- Connection is established via SQLAlchemy with `sslmode="require"`.
```python
engine = create_engine(
    f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}",
    connect_args={"sslmode": "require"}
)
```

✅ Database connection established

## 3. Data Loading

- Apartment data is loaded from the **source schema**.
- District semantic labels are loaded from a **labels schema**.
  
```python
df_apart = load_apartments(engine)
df_labels = load_district_labels(engine)
```
## 4. Data Cleaning & Standardization

- Columns renamed for clarity (`id → apartment_id`, `price_euro → price`, etc.).
- Numeric columns (`price`, `rooms`, `size`) converted to `float`.
- Rows with missing critical data (`price`, `rooms`, `lat`, `lon`) are dropped.
```python
df_apart = df_apart.dropna(subset=["price", "rooms", "lat", "lon"])
```
**Assumption:** Apartments with missing core fields are considered invalid for RAG generation.

## 5. District Label Aggregation

- District labels are cleaned (`#` removed, underscores replaced by spaces).
- Labels are aggregated per district into a list.
```python
df_district_labels_agg = (
    df_labels
    .assign(label=df_labels["label"].str.strip('#').str.replace("_"," "))
    .groupby("district_id")["label"]
    .apply(list)
    .reset_index()
    .rename(columns={"label": "district_tags"})
)
```
## 6. Merging Apartment and District Information

- Apartment data merged with aggregated district labels.
- If a district has no tags, an empty list is assigned.
```python
df["district_tags"] = df["district_tags"].apply(lambda x: x if isinstance(x, list) else [])
```
**Assumption:** Missing district tags imply no notable district characteristics.

## 7. RAG Text Chunk Generation

- Each apartment is formatted into a **template** describing:

 - Apartment attributes (price, rooms, size, floor, type, first tenant)
 - Location (address, neighborhood, district, lat/lon)
 - District characteristics
```python
APARTMENT_TEMPLATE = """
{rooms}-room apartment, priced at {price} EUR per month,
with a living area of {size} square meters.
Located at {address}.

Apartment details:
- Floor: {floor}
- Type: {apt_type}
- First tenant: {first_tenant}

Location:
- Neighborhood: {neighborhood}
- District: {district}
- Geodata: (lat: {lat}, lon: {lon})

District characteristics:
{district_features}
""".strip()
```

- **Metadata** includes structured fields for filtering and retrieval (`price`, `rooms`, `district_id`, `lat`, `lon`).
```python
chunks.append({
    "apartment_id": row["apartment_id"],
    "text": text,
    "metadata": {
        "price": row["price"],
        "rooms": row["rooms"],
        "district_id": int(row["district_id"]),
        "lat": row["lat"],
        "lon": row["lon"]
    }
})
```
## 8. Handling Missing Data

- Apartment fields: replaced with `"unknown"` if missing.
- District tags: empty list if no tags exist.
- First tenant: `"yes"` if available, otherwise `"no"`.
- **Assumption:** Missing fields do not prevent chunk creation, but default values are used to maintain template integrity.

## 9. Data Quality Checks

Checks performed include:
- Required columns exist in the DataFrame.
- `district_tags` column contains lists.
- Each chunk has a valid integer district_id.
- Each chunk's text length > 200 characters.
```python
run_data_quality_checks(df, chunks)
```
✅ All data quality checks passed

## 10. Sample RAG Chunk
```text
2.0-room apartment, priced at 1160.0 EUR per month,
with a living area of 58.0 square meters.
Located at 13629 Siemensstadt Berlin.

Apartment details:
- Floor: 2.0
- Type: Wohnung
- First tenant: yes

Location:
- Neighborhood: Siemensstadt
- District: Spandau
- Geodata: (lat: 52.542456, lon: 13.263422)

District characteristics:
- various sport activities
- pools accessible
- low bike infrastructure
```
## 11. Persisting Chunks

- Generated chunks are saved to JSON for embedding into a RAG system.
```python
with open("../data/apartment_chunks.json", "w", encoding="utf-8") as f:
    json.dump(chunks, f, ensure_ascii=False, indent=2)
```

## 12. Assumptions & Notes

- Apartments with missing `price`, `rooms`, or geolocation are excluded.
- District tags are preprocessed to be human-readable.
- Template ensures **consistent LLM input**, even if some fields are missing.
- No explicit thresholds (e.g., distance to nearby parks) were applied in this pipeline; semantic features rely on pre-labeled district tags.
