# RAG-based Apartment Matching Service

## Overview
A semantic search and recommendation system for Berlin apartments that combines vector embeddings, structured filters, and district features to find the most relevant apartments based on natural language queries.

### Key Features
- 🔍 Semantic search using sentence embeddings (`all-MiniLM-L6-v2`)
- 🏘️ District feature matching with polarity awareness
- 🎯 Structured filters (price, rooms, size, location)
- ⚡ Fast vector search with Elasticsearch


**Current Status:** ⚠️ In Development – Feature polarity filtering needs refinement (see *Known Issues*)
---

## Architecture
```bash
User Query: "3-Zimmer in Prenzlauer Berg bis 3000 mit Kultur und Fahrrad"
    ↓
[Query Parser] → Extract filters (rooms: 3, price ≤ 3000)
    ↓
[Feature Matcher] → Match "Kultur" → culture hub, art district
                  → Match "Fahrrad" → high bike infrastructure
                  → Block "low bike infrastructure"
    ↓
[Embedding Service] → Generate query vector (384 dims)
    ↓
[Elasticsearch KNN] → Vector similarity + filter constraints
    ↓
[Results] → Top-k apartments with scores and features
```
## Project Structure
```bash
rag-matching-service/
├── tests/
│   └── test_retriver.py                                        # Integration tests
│
├── src/
│   ├── embedding_service.py                                    # SentenceTransformer wrapper
│   ├── retriever.py                                            # Main retrieval logic
│
│── scripts/   
│   ├── create_index.py                                         # Elasticsearch index setup
│   ├── generate_embeddings.py                                  # Batch embedding generation
│
│── docs/                      
│   └──readme_Part1.md.txt                                      # Readme to Part 1
│   └──readme_Part2.md.txt                                      # This file
│
├── notebooks/
│   └── 02_data_prepro_and_retriever_usage.ipynb                # Interactive testing & analysis
│
├── .gitignore                                                  # Git ignore rules
```

## Installation
### Prerequisites
- Python 3.10+
- Elasticsearch 8.x
- 4GB+ RAM (for embeddings)

### Setup
```bash
# 1. Clone repository

git clone <your-repo-url>
cd rag-matching-service

# 2. Create virtual environment

python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install dependencies

pip install -r requirements.txt

# 4. Start Elasticsearch (Docker)

docker run -d \
  --name elasticsearch \
  -p 9200:9200 \
  -e "discovery.type=single-node" \
  -e "xpack.security.enabled=false" \
  docker.elastic.co/elasticsearch/elasticsearch:8.11.0

# Verify Elasticsearch is running

curl http://localhost:9200
```
### Dependencies
```txt
# requirements.txt

elasticsearch==8.11.0
sentence-transformers==2.2.2
numpy==1.24.3

# Optional (for notebooks)

jupyter==1.0.0
pandas==2.0.3
```
## Usage
### Step 1: Create Elasticsearch Index
```bash
python scripts/create_index.py
```
*Output:*
✅ Elasticsearch index 'apartments_v2' created

**Index Schema:**

- `embedding`: dense_vector (384 dims, cosine similarity)
- `district_features`: keyword (for exact matching)
- `price`, `rooms`, `size`: float (for range queries)
- `geo`: geo_point (for location-based search)

### Step 2: Generate and Store Embeddings
```bash
# scripts/generate_embeddings.py

- What it does:
1. Loads apartment chunks from `data/apartment_chunks_v2.json`
2. Generates embeddings for 35+ district features
3. Saves feature embeddings to `data/feature_embeddings.json`
4. Processes and indexes all apartment chunks to Elasticsearch

- Output:

✅ Feature embeddings saved
📥 Lese Original-Chunks von: data/apartment_chunks.json
🔄 Verarbeite district_features zu Listen...
✅ Batch indiziert: 100 erfolgreich, 0 fehlgeschlagen
✅ Batch indiziert: 100 erfolgreich, 0 fehlgeschlagen
...
✅ Finaler Batch: 47 erfolgreich, 0 fehlgeschlagen
```
### Step 3: Run Retrieval Tests
```bash
# tests/test_retriever.py

- Example Output:
================================================================================
Test 3: Positive features: bike + gym (should block negative)
================================================================================
Query: '3-room Wohnung under 2000 EUR with bike and gym'

Expected filters:
  - rooms: 3.0
  - price__lte: 2000.0
  - district_features_positive: ['high bike infrastructure', 'gyms accessible']
  - district_features_negative: ['low bike infrastructure', 'low sport coverage']

⏱️  Time: 0.134s
📊 Results found: 2

────────────────────────────────────────────────────────────────────────────────
TOP 3 RESULTS:
────────────────────────────────────────────────────────────────────────────────

[1] Apartment ID: 20260206_10458
    Score: 0.7663
    💰 Price: 1800.0 EUR | 🛏️  Rooms: 3.0 | 📐 Size: 129.0 sqm
    📍 District: Spandau | Neighborhood: Siemensstadt
    ✨ Features (3):
       • various sport activities
       • pools accessible
       • low bike infrastructure
    ⚠️  WARNING: Negative features found: ['low bike infrastructure']
```
### Step 4: Interactive Usage (Jupyter Notebook)
```python
# notebooks/02_data_prepro_and_retriever_usage.ipynb

import json
from src.retriever import ApartmentRetriever

# Load feature embeddings
with open("../data/feature_embeddings.json", "r", encoding="utf-8") as f:
    feature_to_embedding = json.load(f)

# Initialize retriever
retriever = ApartmentRetriever(
    es_host="http://localhost:9200",
    feature_to_embedding=feature_to_embedding
)
# Search
results = retriever.retrieve(
    query="3-Zimmer mit Kultur und guter Verkehrsanbindung bis 2500",
    k=5
)
# Display
for i, result in enumerate(results, 1):
    print(f"[{i}] {result['apartment_id']}")
    print(f"    Price: {result['price']} EUR | Rooms: {result['rooms']}")
    print(f"    Features: {result['district_features'][:3]}")
    print()
```
## Test Results
### Performance Metrics

```bash
| Test Case           | Query Time | Results Found | Success Rate                         |
|---------------------|------------|---------------|--------------------------------------|
| Semantic search     | 2.365s     | 1             | ✅                                   |
| Rooms + Price       | 0.398s     | 2             | ✅                                   |
| Feature matching    | 0.134s     | 2             | ⚠️ Polarity issue                    |
| Culture search      | 0.144s     | 2             | ⚠️ No culture features               |
| Public transport    | 0.285s     | 1             | ⚠️ Wrong apartment type              |
| Negative features   | 0.038s     | 2             | ❌ Not blocked                       |
| Multiple features   | 0.069s     | 1             | ✅                                   |
| First tenant        | 0.037s     | 1             | ✅                                   |
| Edge case           | 0.357s     | 2             | ✅ Found results                     |

Average Query Time: ~0.4s (excluding first query with model loading)
```
### Test Case Highlights
✅ Working Well
```python
# Test 2: Rooms + Price constraint
Query: "2-room apartment under 1500 EUR"
✅ Correctly filtered: rooms=2.0, price≤1500
✅ Fast retrieval: 0.398s
✅ Results: 2 apartments matching criteria
```
```python
# Test 7: Multiple positive features
Query: "3 Zimmer mit Sport, Cafés und guter Infrastruktur bis 2500"
✅ Found apartment with: gyms accessible, pools accessible
✅ All constraints satisfied
✅ Fast: 0.069s
```
```python
# Test 8: First tenant requirement
Query: "2-room first tenant apartment under 1800"
✅ Correctly filtered first_tenant=yes
✅ Price and rooms constraints met
✅ Very fast: 0.037s
```
### ⚠️ Known Issues
**Issue #1: Feature Polarity Not Enforced**
```python
# Test 3: Bike + Gym features
Query: "3-room Wohnung under 2000 EUR with bike and gym"

Expected: Block 'low bike infrastructure'
Actual: ⚠️ Still appearing in results

Result:
  Features: ['various sport activities', 'pools accessible', 'low bike infrastructure']
  ⚠️ WARNING: Negative features found: ['low bike infrastructure']
```
***Issue #2: Semantic Feature Matching Too Broad***
```python
# Test 4: Culture search
Query: "3-Zimmer in Prenzlauer Berg bis 3000 mit Kultur"

Expected: culture hub, art district
Actual: No culture-related features in results
  Features: ['low sport coverage', 'high bike infrastructure', 'low crime rate']
```
**Issue #3: Apartment Type Not Strictly Enforced**
```python
# Test 5: Studio search
Query: "Studio with good public transport under 1200"

Expected: apt_type=Studio
Actual: Returned 2-room apartment instead
  Result: "2.0-room apartment, priced at 300.0 EUR"
```
**Issue #4: Negative Intent Not Blocking**
```python
# Test 6: Avoid nightlife
Query: "2-room apartment without nightlife"

Expected: Block 'active nightlife', 'many late venues'
Actual: ❌ Both features still present in results
  ⚠️ WARNING: Negative features found: ['active nightlife']
```
## How It Works
1. Query Parsing
The retriever extracts structured filters from natural language:
```python
"3-Zimmer bis 2000 mit Fahrrad"
    ↓
{
    "rooms": 3.0,
    "price__lte": 2000.0,
    "district_features_positive": ["high bike infrastructure"],
    "district_features_negative": ["low bike infrastructure"]
}
```
2. Feature Matching with Polarity
District Features (35 total):
```python
POSITIVE_FEATURES = [
    'high bike infrastructure',      # ✅ Good bike access
    'gyms accessible',               # ✅ Sports facilities
    'culture hub',                   # ✅ Cultural venues
    'public transport hub',          # ✅ Transit access
    'low crime rate',                # ✅ Safety
    'many cafes',                    # ✅ Cafe culture
    'various sport activities',      # ✅ Sports variety
    'pools accessible',              # ✅ Swimming pools
    ...
]

NEGATIVE_FEATURES = [
    'low bike infrastructure',       # ❌ Poor bike access
    'low sport coverage',            # ❌ Few sports facilities
    ...
]
```
### Semantic Matching Process:

- Query: "with bike" → Embed query using SentenceTransformer
- Cosine similarity with all 35 feature embeddings
- Match: "high bike infrastructure"  → ✅ Add to positive filters
- Block: "low bike infrastructure" (polarity: negative) → ⛔ Should add to must_not

### Current Implementation:

- Threshold: 0.55 (cosine similarity)
- Max features per query: 3
- Intent detection: keywords like "with", "without", "avoid"


⚠️ **Known Issue:** The must_not clauses are currently not properly enforced in some edge cases.


## API Reference
`ApartmentRetriever`
```python
class ApartmentRetriever:
    def __init__(
        self,
        es_host: str = "http://localhost:9200",
        feature_to_embedding: Dict[str, List[float]] = None
    )
```
**Methods:**
```python
def retrieve(
    self,
    query: str,
    k: int = 10,
    filters: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]
```
**Parameters:**
- query: Natural language search query (German or English)
- k: Number of results to return (default: 10)
- filters: Optional manual filters (overrides parsed filters)

**Returns:**
```python
[
    {
        "apartment_id": "20260206_12345",
        "chunk_id": "20260206_12345_full",
        "score": 0.8234,
        "price": 1850.0,
        "rooms": 3.0,
        "size": 85.0,
        "apt_type": "Wohnung",
        "district": "Friedrichshain-Kreuzberg",
        "neighborhood": "Friedrichshain",
        "district_features": ["high bike infrastructure", "gyms accessible", ...],
        "geo": {"lat": 52.5200, "lon": 13.4050},
        "text": "3.0-room apartment, priced at 1850.0 EUR..."
    },
    ...
]
```
## Troubleshooting
Common Issues
1. Elasticsearch connection failed
```bash
# Check if Elasticsearch is running
curl http://localhost:9200

# Restart container
docker restart elasticsearch

# Check logs
docker logs elasticsearch
```
2. Import errors in Jupyter
```python
# Add autoreload at top of notebook

%load_ext autoreload
%autoreload 2

# Verify imports

import sys
print(sys.path)
```
3. Negative features still appearing ⚠️
```python
# This is a known issue - see Issue #1 and #4 above
# Workaround: Post-filter results in application layer

results = retriever.retrieve(query, k=10)
filtered = [r for r in results 
            if 'low bike infrastructure' not in r['district_features']]
```

4. Known Issues & Roadmap
```bash
### Critical Issues 🔴
- [] **Feature polarity not enforced** (Issue 1, 4)
  - Status: Investigating Elasticsearch query structure
  - Workaround: Post-filter in application layer
  - ETA: Next sprint

- [] **Semantic feature matching too broad** (Issue 2)
  - Problem: "Kultur" not matching "culture hub"
  - Possible cause: Embedding similarity threshold too high
  - Fix: Lower threshold or improve feature embeddings

### Important Improvements 🟡
- [] **Apartment type exact matching** (Issue 3)
  - Current: Fuzzy matching returns wrong types
  - Fix: Use term query instead of semantic matching

- [] **Location filtering** (Prenzlauer Berg not working)
  - Add neighborhood/district exact matching
  - Currently only semantic, should be term query

## Next Steps (Step 3: LLM Ranking)
The current retriever outputs raw search results. **Step 3** will add intelligent re-ranking:

### Planned Features
1. **Group by apartment_id**: Merge chunks from same apartment
2. **LLM Re-ranking**: Use GPT-4/Claude to rank top 3-5 apartments based on:
   - Overall query match
   - Feature alignment
   - Price-value ratio
3. **Generate explanations**: 

   "This apartment matches because it has excellent bike infrastructure 
   and is within your budget of 2000 EUR. The 3 rooms provide ample space."
```
5. Extract highlights: Pull relevant sentences from descriptions
6. Handle negative features: Filter out apartments with blocked features


**Built with:** *Elasticsearch 8.11, Sentence Transformers, Python 3.10*