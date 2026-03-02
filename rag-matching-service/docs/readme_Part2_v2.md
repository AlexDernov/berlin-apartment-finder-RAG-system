# RAG-based Apartment Matching Service

## Overview
A semantic search and recommendation system for Berlin apartments that combines vector embeddings, structured filters, and district features to find the most relevant apartments based on natural language queries.

### Key Features
- 🔍 Semantic search using sentence embeddings (`all-MiniLM-L6-v2`)
- 🏘️ District feature matching with polarity awareness and contextual weighting
- 🎯 Structured filters (price, rooms, size, location, apartment type)
- ⚡ Fast vector search with Elasticsearch (hybrid KNN + filters)
- 🧩 Modular architecture with separated concerns
- 🛡️ Smart rule-based blocking for incompatible features
- ⚖️ Contextual weighting with conflict resolution between categories
- ✅ **Post-Retrieval Filter Validation**: Ensures all returned apartments actually match query filters, preventing irrelevant results
- 📊 **Asymmetrical Price Tolerance**: 200€ cheaper / 50€ more expensive tolerance with fine-grained scoring

---

## Architecture
```bash
User Query: "3-Zimmer in Prenzlauer Berg bis 3000 mit Kultur und Fahrrad"
    ↓
[Query Parser] → Extract filters (rooms: 3, price ≤ 3000, location)
    ↓
[Feature Matcher] → Semantic matching with contextual weights
                  → Match "Kultur" → culture hub, art district
                  → Match "Fahrrad" → high bike infrastructure
                  → Apply conflict resolution & smart rules
                  → Block "low bike infrastructure", "active nightlife"
    ↓
[Apartment Type Detector] → Detect specific apartment types (Penthouse, Loft, etc.)
    ↓
[Embedding Service] → Generate query vector (384 dims)
    ↓
[Query Builder] → Build Elasticsearch query based on intent:
                  STRUCTURED | SEMANTIC | HYBRID
    ↓
[Elasticsearch KNN] → Vector similarity + filter constraints
    ↓
[Local Ranking] → Score based on structured filters with asymmetrical tolerances
    ↓
[**Filter Validation**] → **Strict check against ALL original filters**
    ↓
[Result Formatter] → De-duplicate by apartment_id and format results
    ↓
[**Empty Result Handler**] → **Clear messages when no matches found**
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
- `floor`, `apt_type`, `first_tenant`: keyword (for exact matching)
- `geo`: geo_point (for location-based search)
- `apartment_id`: keyword (for deduplication)

### Step 2: Generate and Store Embeddings
```bash
# scripts/generate_embeddings.py

- What it does:
1. Loads apartment chunks from `data/apartment_chunks_v2.json`
2. Generates embeddings for all district features (from polarity config)
3. Normalized `district_features`
4. Saves feature embeddings to `data/feature_embeddings.json`
5. Generates text embeddings in batches
6. Bulk indexes all documents to Elasticsearch

- Output:

✅ Feature embeddings saved to data/feature_embeddings.json
📥 Loaded original chunks from data/apartment_chunks_v2.json
✅ Batch indexed: 87 success | 0 failed
✅ Apartment embeddings successfully indexed.
```
### Step 3: Run Retrieval Tests
```bash
# tests/test_retriever.py
```
**Highlights from recent tests:**

1. Test 1: Negative Intent (Avoid Nightlife)

**Query:**  
`2-room apartment without nightlife`

#### Expected filters:
- `rooms: 2.0`
- `district_features_negative: ['active nightlife', 'many late venues']`

#### Actual Results:
- ✅ Rooms detected: 2.0  
- ✅ Negative intent detected (threshold reduced to 0.35)  
- ✅ Selected categories: nightlife (0.447), party_scene (0.391)  
- ✅ Blocked features: 5 features including all nightlife-related  
- ✅ Two-stage MUST NOT: Found 1417 valid apartment IDs  
- ✅ Results: 5 apartments, all with NO blocked features  

**Performance:** ⏱️ 0.485s  

#### TOP RESULT EXAMPLE:
```text
Apartment ID: e5e29198ad8143f485...
Score: 0.7193
💰 Price: 1295.0 EUR | 🛏️ Rooms: 2.0 | 📐 Size: 62.0 sqm
📍 District: Steglitz-Zehlendorf | Neighborhood: Lichterfelde
✨ Features: pools accessible, very high bike infrastructure, low crime rate
✅ No blocked features present
```
---

2. Test 2: Multiple Positive Amenities

**Query:**  
`3 Zimmer mit Sport, Cafés und guter Infrastruktur bis 2500`

#### Expected filters:
- `rooms: 3.0`
- `price__lte: 2500.0`
- `district_features_positive: ['gyms accessible', 'many cafes', 'high bike infrastructure']`

#### Actual Results:
- ✅ Rooms detected: 3.0  
- ✅ Price detected: 2500.0€  
- ✅ Category matching: cafes_dining (0.799), sports_recreation (0.762), nightlife (0.588)  
- ✅ Primary categories (≥0.6): cafes_dining, sports_recreation  
- ✅ Auto-blocked: `low sport coverage`  
- ✅ Contextual weighting applied (1.8x boost for primary categories)  
- ✅ Final high boost features: `many cafes`, `high sport coverage`, `various sport activities`  
- ✅ Results: 5 apartments found  

**Performance:** ⏱️ 0.470s  

#### TOP RESULT EXAMPLE:
```text
Apartment ID: a7e4416fe8049c454da821...
Score: 0.7425
💰 Price: 1998.0 EUR | 🛏️ Rooms: 3.0 | 📐 Size: 142.0 sqm
📍 District: Tempelhof-Schöneberg | Neighborhood: Mariendorf
✨ Features: gyms accessible, many cafes, culture hub, public transport hub (15 total)
```
---

3. Test 3: Edge Case with Unrealistic Constraints

**Query:**  
`5-room luxury apartment under 1000 EUR`

#### Expected filters:
- `rooms: 5.0`
- `price__lte: 1000.0`
- `apt_type: Penthouse`

#### Actual Results:
- ✅ Rooms detected: 5.0  
- ✅ Price detected: 1000.0€  
- ✅ Apartment type detected: Penthouse (via "luxury apartment")  
- ✅ Category matching: nightlife (0.427), healthcare (0.394), culture (0.387)  
- ✅ Features extracted and boosted  
- ✅ Post-retrieval validation detected filter violations
- ✅ Result: 0 apartments (correct - no matching apartments exist)
  
**Performance:** ⏱️ 0.042s  

```text
⚠️ Warning: The returned apartments do not match your filters!
   Violated filters: ['rooms: 1.0 instead of 5.0 (±0.5)', 'type: Wohnung instead of Penthouse']
   This means: No apartments in the database match your search criteria.
   Suggested: Loosen your filters (e.g., higher price, different room count)
❌ No results found
```
---

1. Test 4: Transit Access Requirement

**Query:**  
`need good transit access`

#### Expected filters:
- `district_features_positive: ['public transport hub', 'ubahn hub', 'sbahn hub']`

#### Actual Results:
- ✅ Category matching: public_transport (0.492)  
- ✅ Selected category: public_transport  
- ✅ Extracted features: `high public transport hub`, `public transport hub`, `uban hub`  
- ✅ Auto-blocked negative: `low public transport hub`  
- ✅ Results: 5 apartments found with public transport features  

**Performance:** ⏱️ 0.869s  

#### TOP RESULT EXAMPLE:
```text
Apartment ID: cbb5955de2150f24264cc7...
Score: 0.5983
💰 Price: 680.0 EUR | 🛏️ Rooms: 2.0 | 📐 Size: 55.0 sqm
📍 District: Mitte | Neighborhood: Gesundbrunnen
✨ Features: public transport hub, culture hub, art district (19 total)
```
---

5. Test 5: Family-friendly Search with Safety

**Query:**  
`safe area for my children`

#### Expected filters:
- `district_features_positive: ['strong pediatric care', 'low crime rate']`
- `district_features_negative: ['active nightlife', 'many bars']`

#### Actual Results:
- ✅ Feature-relevant detected (best category: family_friendly, 0.424)  
- ✅ Category matching: family_friendly (0.578), safety (0.418)  
- ✅ Context detected: family + safety  
- ✅ SMART RULES: Blocked nightlife features (5 total)  
- ✅ Auto-blocked negatives applied  
- ✅ Results: 5 apartments, all with NO blocked features  

**Performance:** ⏱️ 0.772s  

#### TOP RESULT EXAMPLE:
```text
Apartment ID: 2f426473510322f7e2aa6e...
Score: 0.5948
💰 Price: 611.0 EUR | 🛏️ Rooms: 3.0 | 📐 Size: 77.0 sqm
📍 District: Treptow-Köpenick | Neighborhood: Alt-Treptow
✨ Features: low crime rate, high bike infrastructure
✅ No blocked features present
```
---

6. Test 6: Flatshare (WG) Search with Price Constraint

**Query:**  
`flatshare under 800`

#### Expected filters:
- `apt_type: WG`
- `price__lte: 800.0`

#### Actual Results:
- ✅ Price detected: 800.0€  
- ✅ Apartment type detected: WG (via "flatshare")  
- ✅ Category matching: safety (0.410), shopping_convenience (0.397), nightlife (0.388)  
- ✅ Features extracted: low crime rate, safe streets, shopping destination, etc.  
- ✅ Post-retrieval validation detected filter violations
- ✅ Result: 0 apartments (correct - no WG apartments under 800€ in index)

**Performance:** ⏱️ 0.041s  
```text
⚠️ Warning: The returned apartments do not match your filters!
   Violated filters: ['type: Studio instead of WG']
   This means: No apartments in the database match your search criteria.
❌ No results found
```
---

7. Test 7: Public Transport with Studio

**Query:**  
`Studio with good public transport under 1200`

#### Expected filters:
- `apt_type: Studio`
- `price__lte: 1200.0`
- `district_features_positive: ['public transport hub', 'sbahn hub']`

#### Actual Results:
- ✅ Price detected: 1200.0€  
- ✅ Apartment type detected: Studio  
- ✅ Category matching: public_transport (0.634) - PRIMARY  
- ✅ Auto-blocked: `low public transport hub`  
- ✅ Conflict resolution: bike_infrastructure penalized (0.1x weight)  
- ✅ Results: 5 apartments found  

**Performance:** ⏱️ 0.354s  

#### TOP RESULT EXAMPLE:
```text
Apartment ID: 8048be98eea7906eb2d4fcc905ed39610c44d64f155fe83e566f62803c1fafc3
Score: 1.1319
💰 Price: 1200.0 EUR | 🛏️ Rooms: 3.0 | 📐 Size: 68.0 sqm
📍 District: Neukölln | Neighborhood: Neukölln
✨ Features: public transport hub, bus tram hub, active nightlife
📝 Text: 3.0-room Studio, priced at 1200.0 EUR per month...
```
---

### Performance Summary

| Test Case                          | Query Time | Results | Status |
|------------------------------------|------------|---------|--------|
| Negative Intent (no nightlife)     | 0.485s     | 5       | ✅ All blocked features respected |
| Multiple Positive Amenities        | 0.470s     | 5       | ✅ Contextual weighting working |
| Unrealistic Constraints            | 0.042s     | 0       | ✅ Now correctly returns 0 with validation|
| Transit Access                     | 0.869s     | 5       | ✅ MUST NOT working |
| Family + Safety                    | 0.772s     | 5       | ✅ Smart rules + MUST NOT working |
| Flatshare < 800€                   | 0.041s     | 0       | ✅  Correctly detects no WG apartments |
| Studio + Public Transport          | 0.354s     | 5       | ✅ Conflict resolution working |

**Average Query Time:** ~0.45s (excluding outlier)

## How It Works
### 1. Query Parsing (`query_parser.py`)
```python
"3-Zimmer bis 2000 mit Fahrrad"
→ {
    "rooms": 3.0,
    "price__lte": 2000.0,
    "location_query": {...}  # If location detected
}
```
Multi-strategy extraction with pre-compiled regex patterns for rooms, price, size, floor, and more.


### 2. Apartment Type Detection (`apartment_type_detector.py`)
5-level cascade strategy:
- Exact word boundary matching 
- Keyword substring matching
- Generic query detection
- Embedding-based semantic matching
- Fallback to no filter

### 3. Feature Matching with Polarity (`feature_matcher.py`)
- **Multi-stage pipeline:**
1. Extract meaningful phrases from query
2. Match phrases against feature categories
3. Aggregate category scores (max pooling)
4. Select top categories above threshold
5. Extract features with polarity classification
6. **Apply contextual weighting based on:**
 - Primary (≥0.6) vs secondary categories
 - Conflict relationships (conflicting categories get 0.2x penalty)
 - Negative intent (non-essential categories reduced 90%)
7. Apply smart rules (auto-block nightlife for safety/family contexts)

### 5. Query Building (`query_builder.py`)
**Three retrieval strategies:**
- **STRUCTURED**: Only boolean filters
- **SEMANTIC**: Pure vector search with boosts
- **HYBRID**: Combine KNN with filters + boosts

**Feature boosting:**
- **High boost (5.0)**: Strong preference
- **Medium boost (2.0)**: Moderate preference
- **Negative**: MUST NOT exclusion
  
**Two-stage MUST NOT approach (fully working):**
1. Get IDs of apartments without negative features (Elasticsearch query with MUST NOT)
2. Apply ID filter to KNN query

### 6. Configuration Loading (`config_loader.py`)
Loads all JSON configurations and builds category embeddings:
 - Feature polarity (positive/negative)
 - Feature categories with conflict relationships
 - District mappings (districts & neighborhoods)
 - Category embeddings via description averaging

### 7. Local Ranking with Asymmetrical Tolerances (result_formatter.py)
The system applies asymmetrical tolerances to allow flexible matching while still prioritizing precise results.

| Filter                 | Tolerance            | Scoring Logic                                                                 |
|------------------------|----------------------|-------------------------------------------------------------------------------|
| **Price**              | -200€ / +50€         | Closer to target = higher score (1.3 at perfect match, 0.5 at tolerance edge) |
| **Rooms**              | ±0.5 rooms           | Perfect match = 1.0, within tolerance = 0.9–0.95                            |
| **Size**               | ±5 m²                | Bonus for larger apartments, penalty for smaller ones                       |
| **Apartment Type**     | Exact                | 1.0 for match, 0.6 otherwise                                                 |
| **Floor**              | Exact                | 1.0 for match, 0.7 for similar (e.g., ground floor ↔ EG, top ↔ penthouse)  |
| **District/Neighborhood** | Exact            | 1.0 for match, 0.4–0.5 otherwise                                             |
| **First Tenant**       | Exact                | 1.0 for match, 0.5 otherwise                                                 |

This approach improves ranking quality by balancing strict filtering with user-friendly flexibility.

### 8. Result Validation & Filter Enforcement
After retrieving results from Elasticsearch, the system performs strict validation:

- **Filter Compliance Check**: Every result is checked against ALL original filters:
  - Rooms: ±0.5 tolerance
  - Price: -200€ / +50€ asymmetrical tolerance
  - Size: ±5m² tolerance
  - Apartment type: exact match required
  - Floor, district, neighborhood: exact match required
  - First tenant: exact match required

- **Edge Case Handling**: When no apartments match the filters (e.g., "5-room Penthouse under 1000€"), the system:
  - Detects violations automatically
  - Returns 0 results with helpful message
  - Prevents showing irrelevant apartments

- **Clear User Feedback**: 
```text
⚠️ Warning: The returned apartments do not match your filters!
   Violated filters: ['rooms: 1.0 instead of 5.0 (±0.5)', 'type: Wohnung instead of Penthouse']
   This means: No apartments in the database match your search criteria.
   Suggested: Loosen your filters (e.g., higher price, different room count)
❌ No results found
```
### 9. Result Formatting (result_formatter.py)
- Deduplication by `apartment_id` (prevents multiple chunks of same apartment)
- Safe field access with `.get()` defaults
- Score inclusion with local ranking integration
## Core Components

| Component               | Responsibility                                      | Key Methods                                  |
|-------------------------|----------------------------------------------------|----------------------------------------------|
| ConfigLoader            | Load JSON configs, build embeddings                | `load_feature_polarity()`, `build_feature_categories()` |
| QueryParser             | Extract filters from natural language              | `parse_query_for_filters()`                  |
| FeatureMatcher          | Semantic feature matching with weights             | `match_district_features_semantic()`         |
| ApartmentTypeDetector   | 5-level apartment type detection                   | `parse_apartment_type()`                     |
| QueryBuilder            | Build Elasticsearch queries                        | `build_search_query()`                       |
| ResultFormatter         | Deduplicate and format results                     | `format_results()`, `LocalRanker`            |
| EmbeddingService        | Generate text embeddings                           | `embed_text()`, `embed_batch()`              |

## Next Steps & Project Issues

---

### Issue #1: LLM Response Generator for Apartment Descriptions

**Type:** ✨ Feature Implementation  
**Priority:** High  

#### Description

Create a new module that formats retrieved apartment results into natural language responses using an LLM.

The user provides a search query, and the retriever finds matching apartments with scores.  
The LLM should generate user-friendly descriptions for the top 5–10 apartments, ranked by Elasticsearch score.

---

#### Tasks

##### 1️⃣ Create `src/response_generator.py`

```python
"""
LLM Response Generator for Apartment Search Results (Open-Source Version).
Uses Ollama for local, free inference.
"""
from typing import List, Dict, Any, Optional
import requests
import json


class ResponseGenerator:
    """
    Generates user-friendly apartment descriptions using a local LLM via Ollama.
    
    Takes ranked search results and formats them into readable,
    personalized apartment listings based on the original query.
    """
    
    def __init__(self, model: str = "phi3:mini", ollama_host: str = "http://localhost:11434"):
        """
        Initialize the ResponseGenerator with Ollama configuration.
        
        Args:
            model: Ollama model to use (phi3:mini, llama3.2:1b, mistral:7b, etc.)
            ollama_host: Ollama API endpoint
        """
        self.model = model
        self.ollama_host = ollama_host
        self.api_url = f"{ollama_host}/api/generate"
        
        # Test connection
        self._check_ollama()
    
    def _check_ollama(self):
        """Verify Ollama is running and model is available."""
        try:
            response = requests.get(f"{self.ollama_host}/api/tags")
            if response.status_code == 200:
                models = response.json().get('models', [])
                model_names = [m['name'] for m in models]
                if not any(self.model in m for m in model_names):
                    print(f"⚠️ Model {self.model} not found. Pull it with: ollama pull {self.model}")
            else:
                print("⚠️ Ollama not responding. Is it running?")
        except:
            print("⚠️ Cannot connect to Ollama. Run: ollama serve")
    
    def generate_response(
        self, 
        query: str, 
        results: List[Dict[str, Any]], 
        max_results: int = 10
    ) -> str:
        """
        Generate a natural language response with apartment listings.
        
        Args:
            query: Original user search query
            results: Ranked apartment results from retriever
            max_results: Maximum number of apartments to include
              
        Returns:
            str: Formatted response with apartment descriptions
        """
        if not results:
            return "❌ Leider wurden keine passenden Wohnungen gefunden."
        
        # Take top results
        top_results = results[:max_results]
        
        # Build prompt
        prompt = self._build_prompt(query, top_results)
        
        # Generate response via Ollama
        response = self._call_ollama(prompt)
        
        return response
    
    def _build_prompt(self, query: str, results: List[Dict[str, Any]]) -> str:
        """Build prompt for LLM with query and apartment data."""
        prompt = f"""Du bist ein hilfreicher Wohnungsvermittler in Berlin. 
Der Nutzer sucht mit folgender Anfrage: "{query}"

Hier sind die top {len(results)} passenden Wohnungen, sortiert nach Relevanz:

"""
        for i, apt in enumerate(results, 1):
            features = apt.get('district_features', [])
            features_str = ', '.join(features[:5]) if features else 'Keine besonderen Merkmale'
            
            prompt += f"""
{i}. Wohnung:
   - Preis: {apt.get('price', 'N/A')} EUR
   - Zimmer: {apt.get('rooms', 'N/A')}
   - Größe: {apt.get('size', 'N/A')} qm
   - Bezirk: {apt.get('district', 'N/A')}
   - Kiez: {apt.get('neighborhood', 'N/A')}
   - Besonderheiten: {features_str}
   - Relevanz-Score: {apt.get('score', 0):.3f}

"""
        
        prompt += """Erstelle eine freundliche, hilfreiche Antwort für den Nutzer:

1. Beginne mit einer kurzen Zusammenfassung der Suchergebnisse
2. Liste jede Wohnung übersichtlich auf (mit Emojis)
3. Erkläre kurz, warum jede Wohnung zur Suchanfrage passt
4. Betone besonders die Merkmale, die der Nutzer gesucht hat

Formatiere die Antwort klar und einladend."""
        
        return prompt
    
    def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API with prompt."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.7,
                "num_predict": 800
            }
        }
        
        try:
            response = requests.post(self.api_url, json=payload)
            if response.status_code == 200:
                return response.json().get('response', '')
            else:
                return f"Fehler bei der LLM-Anfrage: {response.status_code}"
        except Exception as e:
            return f"Fehler bei der Verbindung zu Ollama: {e}"
    
    def format_simple(self, results: List[Dict[str, Any]], max_results: int = 10) -> str:
        """
        Simple fallback formatter ohne LLM.
        """
        output = f"🏠 Gefundene Wohnungen ({len(results[:max_results])}):\n\n"
        
        for i, apt in enumerate(results[:max_results], 1):
            features = apt.get('district_features', [])
            features_str = ', '.join(features[:3]) if features else '-'
            
            output += f"{i}. **{apt.get('apt_type', 'Wohnung')}** "
            output += f"in {apt.get('neighborhood', apt.get('district', 'Berlin'))}\n"
            output += f"   💰 {apt.get('price', 'N/A')} EUR | 🛏️ {apt.get('rooms', 'N/A')} Zi. | 📐 {apt.get('size', 'N/A')} qm\n"
            output += f"   ✨ Features: {features_str}\n"
            output += f"   📊 Relevanz: {apt.get('score', 0):.3f}\n\n"
        
        return output
```

---

### Issue #2: Streamlit Web Interface

**Type:** 🎨 Frontend Implementation  
**Priority:** High  

#### Description

Create a user-friendly web interface using Streamlit where users can enter natural language queries and view results on a Berlin map.

**Tasks:**

- Implement `app.py` with search interface
- Add interactive map with apartment locations
- Deploy on Hugging Face Spaces (free)

---

## API Reference
`ApartmentRetriever`
```python
class ApartmentRetriever:
    def __init__(
        self,
        es_host: str = "http://localhost:9200",
        feature_to_embedding: Dict[str, List[float]] = None,
        config_path: str = "config",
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