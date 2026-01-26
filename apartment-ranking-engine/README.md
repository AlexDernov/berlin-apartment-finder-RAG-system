# Database Study & Schema Transformation Reasoning

**Dataset**: `long_term_listings`

* Rows: **1,167**
* Columns: **21**
* Target: **Nested JSON documents** for Elasticsearch / OpenSearch
* Final implementation: `src/database/schema_converter.py`

---

## 1. Project Context & Objectives

The goal of this work is to analyze a relational table (`long_term_listings`) and design a **clean, explicit, and ranking-friendly schema transformation** into nested JSON documents.

Key objectives:

* Preserve **semantic meaning** of real-estate attributes
* Avoid destructive cleaning (no blind `fillna(0)` or rounding)
* Prepare the data for:

  * Filtering (price, rooms, area, location)
  * Scoring & ranking (value-for-money, distance, preferences)
  * Geo queries (maps, distance-based relevance)

This transformation intentionally mirrors how **Elasticsearch prefers structured documents**, rather than flat SQL-style rows.

---

## 2. Column Selection Strategy

Columns were evaluated based on **ranking value**, **filter usefulness**, and **data quality**.

### 2.1 Columns Kept (and Why)

| Column            | Pandas dtype | Importance | Reasoning                | Notes                                    |
| ----------------- | ------------ | ---------- | ------------------------ | ---------------------------------------- |
| `id`              | object       | High       | Stable unique identifier | Used as document `_id`                   |
| `type`            | object       | High       | Property type filtering  | Wohnung, WG, Studio, Haus, …             |
| `price_euro`      | int64        | High       | Primary cost metric      | Whole € values, strong ranking signal    |
| `number_of_rooms` | float64      | High       | Capacity & family fit    | Decimal values (2.5, 3.5) are meaningful |
| `surface_m2`      | float64      | High       | Size & price/m² scoring  | Decimals common, must be preserved       |
| `floor`           | float64      | Medium     | Preference & comfort     | -1 valid (basement), 0 = ground floor    |
| `street`          | object       | Medium     | Address relevance        | Many nulls, optional                     |
| `house_number`    | object       | Low–Medium | Address precision        | Often missing                            |
| `neighborhood`    | object       | High       | Local preference scoring | Weißensee, Mitte, …                      |
| `district`        | object       | High       | Macro location filter    | Pankow, Mitte, Kreuzberg                 |
| `postal_code`     | int64        | Medium     | Geo fallback & filtering | Stored as string in JSON                 |
| `city`            | object       | High       | City-level filter        | Always Berlin in dataset                 |
| `latitude`        | float64      | High       | Geo-distance queries     | Required for maps & ranking              |
| `longitude`       | float64      | High       | Geo-distance queries     | Valid coverage                           |
| `url`             | object       | Low        | Source traceability      | Link to original listing                 |

---

### 2.2 Columns Discarded (Intentionally)

These columns were excluded because they add **little to no value** for ranking or filtering, or are redundant.

| Column            | Reason for exclusion                   |
| ----------------- | -------------------------------------- |
| `name`            | Marketing text, not useful for ranking |
| `first_tenant`    | Rarely used in search relevance        |
| `address`         | Redundant with street + house number   |
| `geometry`        | Superseded by lat/lon                  |
| `district_id`     | Numeric ID without semantic value      |
| `neighborhood_id` | Same as above                          |

---

## 3. Data Quality Observations & Parsing Decisions

### 3.1 Missing Values

| Pattern      | Columns                       | Decision       | Reasoning                            |
| ------------ | ----------------------------- | -------------- | ------------------------------------ |
| Frequent NaN | rooms, surface, floor, street | Keep as `None` | Missing ≠ zero; avoids false filters |

> Missing values are propagated as `null` in JSON to allow Elasticsearch to **skip them safely** in queries.

---

### 3.2 Decimal Precision

| Columns           | Decision   | Why it matters                     |
| ----------------- | ---------- | ---------------------------------- |
| `number_of_rooms` | Keep float | 2.5 / 3.5 rooms are standard in DE |
| `surface_m2`      | Keep float | Accurate price-per-m² scoring      |

Rounding would destroy **real semantic meaning**.

---

### 3.3 Floor Semantics

| Value | Meaning           | Handling            |
| ----- | ----------------- | ------------------- |
| `-1`  | Basement (Keller) | Kept as-is          |
| `0`   | Ground floor      | Kept                |
| `1+`  | Upper floors      | Kept                |
| `NaN` | Unknown           | Converted to `None` |

Floor preference is intentionally **not normalized at ingestion** and left to ranking logic.

---

### 3.4 Price Integrity

* Prices range roughly from **€347 to €4,437+**
* Outliers exist but are **valid listings**

Decision:

* Keep raw values
* Handle normalization / clipping **later in scoring**, not ingestion

---

### 3.5 Geo Coordinates Safety

| Risk                | Decision             |
| ------------------- | -------------------- |
| `(0,0)` Null Island | Exclude if value ≈ 0 |

Only valid lat/lon pairs are emitted to prevent broken geo queries.

---

## 4. Nested Document Design (Elasticsearch Mental Model)

### 4.1 Why Nested?

Document stores prefer **logical grouping** over flat schemas:

* Easier querying
* Cleaner scoring scripts
* Better long-term extensibility

---

### 4.2 Final Document Structure

```json
{
    "id": "STU_330_11_12459",
    "type": "Studio",
    "price": 330,
    "rooms": 1.0,
    "area_m2": 11.0,
    "floor": 2.0,
    "location": {
      "street": "Ostendstraße",
      "house_number": null,
      "neighborhood": "Oberschöneweide",
      "district": "Treptow-Köpenick",
      "postal_code": "12459",
      "city": "Berlin"
    },
    "coordinates": {
      "lat": 52.457292,
      "lon": 13.535161
    },
    "url": "https://www.immowelt.de/expose/ed95cecb-f398-4c58-beed-255362d5e0cb?ln=classified_search_results&serp_view=list&search=distributionTypes%3DRent%26estateTypes%3DHouse%2CApartment%26locations%3DAD08DE8634%26projectTypes%3DNew_Build%2CFlatsharing%2CStock%26page%3D16&m=classified_search_results_classified_classified_detail_XL"
  }
```

---

## 5. Code-Level Design Principles

The transformation code follows these principles:

* **Explicit casting** (`safe_num`, `safe_str`, `safe_coord`)
* **No silent defaults** (no guessing missing values)
* **Domain-aware handling** (floors, decimals, geo data)
* **Ranking-first mindset** (preserve signal, decide later)

This makes the pipeline robust, debuggable, and suitable for production search systems.

---

## 6. What This Enables Downstream

This schema directly supports:

* Hard filters (price ≤ X, rooms ≥ Y)
* Soft ranking (distance to target, price/m²)
* Geo-distance scoring
* User preference weighting
* Future enrichment (amenities, building features, ML scores)

---

## 7. Summary

This transformation is intentionally **conservative at ingestion** and **expressive at schema level**.

> Clean data contracts now → flexible ranking later.

The result is a document model that aligns with **real estate semantics**, **Elasticsearch best practices**, and **scalable ranking design**.

---

## 1.4 Hard Filter Layer – Initial Candidate Retrieval

### Purpose & Position in the Pipeline

After transforming the raw SQL table into clean, nested JSON documents (Section 1.2), the next step in the retrieval pipeline is **hard filtering**.

**Hard filters** apply *non-negotiable* user constraints before any scoring or ranking occurs. Their purpose is to:

* Eliminate listings that are fundamentally unacceptable to the user
* Reduce the candidate set size early (performance & clarity)
* Ensure scoring logic is only applied to valid options

This layer is conceptually equivalent to:

* A `WHERE` clause in SQL
* `must` clauses in Elasticsearch / OpenSearch

No weighting, preferences, or soft trade-offs exist at this stage.

---

### Design Principles

The hard filter implementation intentionally follows these principles:

1. **Binary logic only**
   Each listing either *passes* or *fails*. There is no partial credit.

2. **Fail-fast evaluation**
   As soon as one constraint fails, the listing is rejected.

3. **Strict missing-value semantics**
   If a required field is missing (`None`) and the user specified a constraint → reject.

4. **Schema-aligned filtering**
   Filters operate on the processed document structure produced by `schema_converter.py`.

5. **Clear separation of concerns**
   Hard filtering ≠ scoring ≠ ranking. Each responsibility lives in its own module.

---

### Supported Hard Constraints

All filters are optional; only provided constraints are enforced.

| Category     | User Request Key      | Field Used            | Notes                            |
| ------------ | --------------------- | --------------------- | -------------------------------- |
| Price        | min_price / max_price | price                 | Numeric, inclusive bounds        |
| Rooms        | min_rooms / max_rooms | rooms                 | Supports decimals (2.5, 3.5)     |
| Area         | min_area / max_area   | area_m2               | Surface in square meters         |
| Floor        | min_floor / max_floor | floor                 | -1 supported (basement)          |
| City         | city                  | location.city         | Exact match, case-insensitive    |
| District     | district              | location.district     | Exact match, case-insensitive    |
| Neighborhood | neighborhood          | location.neighborhood | Exact match, case-insensitive    |
| Type         | type                  | type                  | e.g. Wohnung, Studio, Maisonette |

---

### Implementation Overview (`src/engine/filters.py`)

The hard filtering logic is split into small, testable units:

* `_norm_str` → canonicalizes string input (strip + lowercase)
* `_passes_hard_filters` → evaluates one listing against all active constraints
* `hard_filter` → applies the predicate across all listings

This mirrors how real-world search systems structure candidate retrieval logic.

#### Key Design Choice: Predicate Function

Encapsulating constraint logic inside `_passes_hard_filters` provides:

* Improved readability
* Easy unit testing
* Simple extensibility for new filters
* Clear conceptual mapping to search-engine "must match" logic

---

### Example: Hard Filter Flow

**User request**:

* Minimum 3 rooms
* Maximum price €1800
* City = Berlin

**Evaluation logic**:

1. Reject listings missing `price` or `rooms`
2. Reject listings outside numeric bounds
3. Reject listings outside required city
4. Pass remaining listings downstream to scoring

Only listings that satisfy *all* conditions are returned.

---

### Testing Strategy (Notebook-Based Validation)

Hard filter behavior is validated interactively using:

```
notebooks/02_filter_testing.ipynb
```

The notebook:

* Loads processed JSON documents from `data/processed/`
* Applies realistic user search scenarios
* Prints human-readable summaries of matched listings
* Confirms edge cases (case-insensitivity, whitespace, strict failures)

#### Example Scenarios Tested

* Family apartment search (rooms + price + city)
* Excluding basement / ground floor units
* Budget studio constraints
* Case- and whitespace-insensitive location matching

Observed results confirm:

* Correct strict filtering behavior
* Proper handling of missing fields
* Robust normalization of user input

---

### Why Hard Filtering Comes *Before* Scoring

Applying hard constraints early:

* Prevents irrelevant listings from influencing ranking
* Simplifies scoring logic (assumes valid inputs)
* Matches industry-standard search pipelines

In Elasticsearch terms:

* Hard filters → `bool.must`
* Scoring logic → `function_score` / `script_score`

---

## Repository Structure (Final State)

The project is organized to reflect a clean data pipeline:

```
APARTMENT-RANKING-ENGINE/
├── data/
│   ├── raw/                # Original CSV input
│   └── processed/          # Nested JSON documents
├── notebooks/              # Exploration & validation
│   ├── 01_data_exploration.ipynb
│   └── 02_filter_testing.ipynb
├── src/
│   ├── database/
│   │   └── schema_converter.py
│   └── engine/
│       └── filters.py
└── run_converter.py
```

