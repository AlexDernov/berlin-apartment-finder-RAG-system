# RAG-based Apartment Matching Service

## Overview
A semantic search and recommendation system for Berlin apartments that combines vector embeddings, structured filters, and district features to find the most relevant apartments based on natural language queries.

### Key Features
- 🔍 Semantic search using sentence embeddings (`all-MiniLM-L6-v2`)
- 🏘️ District feature matching with polarity awareness
- 🎯 Structured filters (price, rooms, size, location)
- ⚡ Fast vector search with Elasticsearch
- 🧩 Modular architecture with separated concerns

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
[Apartment Type Detector] → Detect specific apartment types (Penthouse, Loft, etc.)
    ↓
[Embedding Service] → Generate query vector (384 dims)
    ↓
[Query Builder] → Build Elasticsearch query with filters + boosts
    ↓
[Elasticsearch KNN] → Vector similarity + filter constraints
    ↓
[Result Formatter] → De-duplicate and format results
    ↓
[Results] → Top-k apartments with scores and features
```
## Project Structure
```bash
rag-matching-service/
├── tests/
│   └── test_retriever.py                                        # Integration tests
│
├── config/
│   ├── district_mappings.json                                  # Districts & neighborhoods mapping
│   ├── feature_categories.json                                 # Feature → category mapping
│   └── feature_polarity.json                                   # Feature → positive/negative mapping
│
├── src/
│   ├── __init__.py                                             # Src package init
│   ├── embedding_service.py                                    # SentenceTransformer wrapper
│   │
│   ├── retrievers/                                             # Retrieval modules
│   │   ├── __init__.py                                         # Package exports
│   │   ├── base.py                                             # Main ApartmentRetriever class
│   │   ├── config_loader.py                                    # JSON config loading
│   │   ├── query_parser.py                                     # Natural language parsing
│   │   ├── feature_matcher.py                                  # Semantic feature matching
│   │   ├── apartment_type_detector.py                          # Apartment type detection
│   │   ├── query_builder.py                                    # Elasticsearch query construction
│   │   └── result_formatter.py                                 # Result deduplication
│   │
│   └── utils/
│       ├── __init__.py                                         # Utils package init
│       └── similarity.py                                       # Cosine similarity utilities
│
├── scripts/   
│   ├── create_index.py                                         # Elasticsearch index setup
│   └── generate_embeddings.py                                  # Batch embedding generation
│
├── docs/                      
│   ├── readme_Part1.md                                         # Readme to Part 1
│   └── readme_Part2.md                                         # Readme to Part 2 old structure
│   └── readme_Part2_v2.md                                         # This file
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
2. Generates embeddings for 36 polarities and 11 categories
3. Normalized `district_features`
4. Saves feature embeddings to `data/feature_embeddings.json`
5. Processes and indexes all apartment chunks to Elasticsearch

- Output:

✅ Feature embeddings saved
📥 Loaded original chunks from data/apartment_chunks.json
✅ Final batch: 47 successfully indexed, 0 failed
```
### Step 3: Run Retrieval Tests
```bash
# tests/test_retriever.py
```
**Highlights from recent tests:**

1. Culture-focused + Location (Prenzlauer Berg)
- Query: "3-Zimmer in Prenzlauer Berg bis 3000 mit Kultur"
- ✅ Positive intent detected, high boost applied: ['culture hub', 'art district', 'music district']
- ✅ Neighborhood filter applied correctly
- Results: 2 apartments, both with art district and music district

2. Public Transport Requirement
- Query: "Studio with good public transport under 1200"
- ✅ Feature matching applied: ['uban hub', 'sbahn hub', 'public transport hub']
- Results: 3 apartments

3. Negative Intent: Avoid Nightlife
- Query: "2-room apartment without nightlife"
- ✅ Negative intent detected, blocked ['active nightlife', 'many late venues']
- Results: 2 apartments, no blocked features

4. Multiple Positive Amenities
- Query: "3 Zimmer mit Sport, Cafés und guter Infrastruktur bis 2500"
- ✅ High boost for ['many cafes', 'dining and drinks hub', 'good venue selection']
- Results: 2 apartments

5. First Tenant Filter
- Query: "2-room first tenant apartment under 1800"
- ✅ Structured filter applied
- Results: 5 apartments

6. Edge Case: Unrealistic Constraints
- Query: "5-room luxury apartment under 1000 EUR"
- ❌ No results found

7. Floor Preference + Nightlife
- Query: "top floor apartment with active nightlife"
- ✅ High boost applied: ['active nightlife', 'many evening venues', 'many late venues']
- Results: 2 apartments

8. Transit Access
- Query: "need good transit access"
- ✅ Semantic + feature matching applied
- Results: 2 apartments

9. Elderly-friendly Search
- Query: "place for elderly person"
- ✅ Positive: ['strong primary adult care', 'many pharmacies', 'core primary care hub']
- ✅ Blocked Negatives: ['active nightlife', 'many evening venues', 'many late venues', 'dining and drinks hub', 'good venue selection']
- ⚠️ Issue: Apartments with active nightlife still appear in results
- Results: 2 apartments (but both contain blocked features)

1.  Family-friendly + Safety
- Query: "safe area for my children"
- ✅ Positive: ['strong pediatric care', 'low crime rate']
- ✅ Blocked Negatives: 'active nightlife', 'many evening venues', 'many late venues', 'dining and drinks hub', 'good venue selection'
- ⚠️ Issue: Apartments with active nightlife still appear in results
- Results: 2 apartments (but both contain blocked features)

11. Flatshare under 800 EUR
- Query: "flatshare under 800"
- ❌ No results found

## How It Works
### 1. Query Parsing (`query_parser.py`)
```python
"3-Zimmer bis 2000 mit Fahrrad"
→ {
    "rooms": 3.0,
    "price__lte": 2000.0,
    "district_features_positive": ["high bike infrastructure"],
    "district_features_negative": ["low bike infrastructure"]
}
```
### 2. Apartment Type Detection (`apartment_type_detector.py`)
Multi-strategy detection with 5 levels:
- Exact word boundary matching
- Keyword substring matching
- Generic query detection
- Embedding-based semantic matching
- Fallback to no filter

### 3. Feature Matching with Polarity (`feature_matcher.py`)
- **Positive Features**: high bike infrastructure, gyms accessible, culture hub, public transport hub, many cafes, pools accessible, etc.
- **Negative Features**: low bike infrastructure, low sport coverage, active nightlife, many bars, etc.
- **Smart Rules**: Auto-block nightlife for safety/family/elderly contexts

### 4. Semantic Matching Process
1. Extract meaningful phrases from query
2. Match phrases against feature categories
3. Aggregate category scores (max pooling)
4. Select top categories above threshold
5. Extract features with polarity classification
6. Apply smart incompatibility rules

### 5. Query Building (`query_builder.py`)
**Three retrieval strategies:**
- **STRUCTURED**: Only boolean filters
- **SEMANTIC**: Pure vector search with boosts
- **HYBRID**: Combine KNN with filters + boosts

**Feature boosting:**
- **High boost (5.0)**: Strong preference
- **Medium boost (2.0)**: Moderate preference
- **Negative**: MUST NOT exclusion

### 6. Hybrid Retrieval
- Combines structured filters (price, rooms, first tenant, apartment type)
- Feature boosts: high, medium, negative (must_not)
- KNN search in Elasticsearch → Top-k apartments
- De-duplication by apartment_id

⚠️ **Known Issue**: Some must_not clauses still not fully enforced in edge cases

## Test Results
### Performance Metrics

| Test Case | Query Time | Results Found | Notes / Status |
|-----------|------------|---------------|----------------|
| Culture + Location | 4.173s | 2 | ✅ Positive intent & neighborhood filter |
| Public Transport | 0.652s | 3 | ✅ Feature matching applied |
| Negative Intent (no nightlife) | 0.359s | 2 | ✅ Blocked features |
| Multiple Features | 0.353s | 2 | ✅ High boost applied |
| First Tenant | 0.160s | 5 | ✅ Structured filter |
| Unrealistic Constraint | 0.063s | 0 | ❌ No results |
| Floor Preference + Nightlife | 0.133s | 2 | ✅ Hybrid search, high boost |
| Transit Access | 0.651s | 2 | ✅ Semantic + feature boost |
| Elderly-friendly | 4.019s | 2 | ✅ Positive & negative features applied |
| Family + Safety | 0.546s | 2 | ✅ Negative features blocked |
| Flatshare < 800 EUR | 0.035s | 0 | ❌ No results |

**Average Query Time:** ~0.6s (including hybrid + semantic processing)

## 🎯 New Issues

### Issue #1: Enhance District Feature Labeling for Public Transport
**Type:** 🔍 Investigation & Data Enhancement
**Priority:** Medium
**Description:** 
Create a temporary JSON file with more detailed and granular labels for district features, focusing particularly on public transport infrastructure. Currently, bike infrastructure has more varied labeling (e.g., "high bike infrastructure", "very high bike infrastructure", "medium bike infrastructure", "low bike infrastructure") compared to public transport features which are less differentiated.

**Hypothesis:**
The richer vocabulary for bike infrastructure leads to better semantic matching for bike-related queries, while public transport queries suffer from limited label variety.

**Tasks:**
- Create `config/feature_labels_detailed.json` with expanded public transport labels
- Include variations like: "excellent public transport", "sbahn station nearby", "ubahn within 5min", "multiple bus lines", "tram connection", "24h public transport", "night bus service"
- Test queries: "good public transport", "sbahn anbindung", "verkehrsanbindung", "nahverkehr"
- Compare results before and after enhanced labeling

**Expected Outcome:**
Improved semantic matching for public transport queries, comparable to bike infrastructure matching quality.

---

### Issue #2: Implement Ranking Algorithm for Apartment Results
**Type:** ✨ Feature Enhancement
**Priority:** High
**Description:**
Add a post-retrieval ranking algorithm to sort the most relevant apartments more intelligently. Currently, results are primarily ranked by Elasticsearch's native scoring based on vector similarity and feature boosts. A secondary ranking layer could improve result quality.

**Tasks:**
- Implement `ranker.py` with scoring functions for:
  - Query-feature alignment score
  - Price-value ratio calculation
  - Location desirability score
  - Feature completeness score
- Combine with existing Elasticsearch scores using weighted formula
- Add configuration for ranking weights

**Example Scoring:**
```python
final_score = (
    es_score * 0.4 +
    feature_alignment * 0.3 +
    price_value_ratio * 0.2 +
    location_score * 0.1
)
```
**Expected Outcome:**
More relevant apartments appear in top positions, better user satisfaction.

### Issue #7: Add Feature Weights Configuration
**Type:** ⚙️ Configuration Enhancement  
**Priority:** Medium  

**Description:**  
Implement a weighted scoring system for district features, allowing certain features to have higher importance than others. Currently, all matched features contribute equally to boosting.

**Tasks:**
- Create `config/feature_weights.json` with importance scores (1.0-5.0) for each feature
- Integrate weights into `query_builder.py` boost calculations
- Example weights:
  ```json
  {
    "sbahn hub": 4.5,
    "public transport hub": 4.0,
    "high bike infrastructure": 3.5,
    "culture hub": 3.0,
    "many cafes": 2.0,
    "gyms accessible": 2.0
  }
  ````
- Update feature matching to multiply category similarity by feature weight
- Add weight normalization to prevent extreme scores

**Expected Outcome:**
More nuanced ranking where critical features (like public transport) have stronger influence than nice-to-have amenities.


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

**Built with:** *Elasticsearch 8.11, Sentence Transformers, Python 3.10*