import time
import json
import sys
import os
from src.retrievers import ApartmentRetriever

# ---------------------------------------------------------------------
# Dynamic project path resolution
# ---------------------------------------------------------------------
# Determine script location and project root at runtime to ensure
# imports and file paths work regardless of execution context.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))   # src/
# rag-matching-service/
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(PROJECT_DIR, "data")

# Add project root to PYTHONPATH so `src.*` imports work reliably
sys.path.insert(0, PROJECT_DIR)

# ---------------------------------------------------------------------
# Load precomputed district feature embeddings
# ---------------------------------------------------------------------
FEATURE_EMBEDDINGS_PATH = os.path.join(DATA_DIR, "feature_embeddings.json")

print(f"Loading feature embeddings from: {FEATURE_EMBEDDINGS_PATH}")

# Validate that the embeddings file exists and fail fast if not
if not os.path.exists(FEATURE_EMBEDDINGS_PATH):
    print(f"❌ File not found: {FEATURE_EMBEDDINGS_PATH}")
    print(f"Available files in {DATA_DIR}:")
    if os.path.exists(DATA_DIR):
        for f in os.listdir(DATA_DIR):
            print(f"  - {f}")
    else:
        print(f"❌ Data directory does not exist: {DATA_DIR}")
    sys.exit(1)

# Load feature → embedding mapping
with open(FEATURE_EMBEDDINGS_PATH, "r", encoding="utf-8") as f:
    feature_to_embedding = json.load(f)

print(f"✅ Loaded {len(feature_to_embedding)} feature embeddings\n")

# ---------------------------------------------------------------------
# Test query definitions
# ---------------------------------------------------------------------
# Each test case includes:
# - Natural language query
# - Expected parsed filters (for verification/debugging)
# - Short description of the scenario being tested
test_queries = [

    {
        "query": "3-Zimmer in Prenzlauer Berg bis 3000 mit Kultur",
        "expected_filters": {
            "rooms": 3.0,
            "price__lte": 3000.0,
            "district_features_positive": ["culture hub", "art district"]
        },
        "description": "Culture-focused search with location intent"
    },

    << << << < HEAD
    # {
    #    "query": "2-room apartment without nightlife",
    #    "expected_filters": {
    #        "rooms": 2.0,
    #        "district_features_negative": [
    #            "active nightlife",
    #            "many late venues"
    #        ]
    #    },
    #    "description": "Negative intent (avoid nightlife)"
    # },
    {
        "query": "3 Zimmer mit Sport, Cafés und guter Infrastruktur bis 2500",
        "expected_filters": {
            "rooms": 3.0,
            "price__lte": 2500.0,
            "district_features_positive": [
                "gyms accessible",
                "many cafes",
                "high bike infrastructure"
            ]
        },
        "description": "Multiple positive amenities"
    },
    == == == =
    {
        "query": "2-room apartment without nightlife",
        "expected_filters": {
            "rooms": 2.0,
            "district_features_negative": [
                "active nightlife",
                "many late venues"
            ]
        },
        "description": "Negative intent (avoid nightlife)"
    },
    # {
    #    "query": "3 Zimmer mit Sport, Cafés und guter Infrastruktur bis 2500",
    #    "expected_filters": {
    #        "rooms": 3.0,
    #        "price__lte": 2500.0,
    #        "district_features_positive": [
    #            "gyms accessible",
    #            "many cafes",
    #            "high bike infrastructure"
    #        ]
    #    },
    #    "description": "Multiple positive amenities"
    # },
    >>>>>> > rag-score-bug-fix
    # {
    #    "query": "2-room first tenant apartment under 1800",
    #   "expected_filters": {
    #      "rooms": 2.0,
    #     "price__lte": 1800.0,
    #    "first_tenant": "yes"
    # },
    # "description": "First-tenant requirement"
    # },
    # {
    #    "query": "5-room luxury apartment under 1000 EUR",
    #    "expected_filters": {
    #        "rooms": 5.0,
    #        "price__lte": 1000.0
    #     },
    #    "description": "Edge case with unrealistic constraints"
    # },
    #    {
    #       "query": "top floor apartment with active nightlife",
    #      "expected_filters": {
    #        "apt_type": "Penthouse",
    #         "district_features_positive": ["active nightlife"]
    #   },
    #  "description": "Floor preference (top floor)"
    # },
    # {

    #     "query": "need good transit access",
    #     "expected_filters": {
    #         "district_features_positive": ["ubahn hub", "sbahn hub", "public transport hub"]
    #     },
    #     "description": "Transit access requirement"
    # },
    # {
    #    "query": "place for elderly person",
    #   "expected_filters": {
    #      "district_features_positive": ["strong primary adult care", "many pharmacies", "core primary care hub"],
    #     "district_features_negative": ["active nightlife", "many bars"]
    #   },
    #  "description": "Elderly-friendly search with positive and negative feature constraints"
    # },
    {
        "query": "safe area for my children",
        "expected_filters": {
            "district_features_positive": ["strong pediatric care", "low crime rate"],
            "district_features_negative": ["active nightlife", "many bars"]
        },
        "description": "Family-friendly search with safety considerations"
    },
    << << << < HEAD
    {
        "query": "flatshare under 800",
        "expected_filters": {
            "apt_type": "WG",
            "price__lte": 800.0
        },
        "description": "Flatshare (WG) search with price constraint"
    },
    # {
    #     "query": "Studio with good public transport under 1200",
    == == == =
    # {
    #    "query": "flatshare under 800",
    #    "expected_filters": {
    #        "apt_type": "WG",
    #        "price__lte": 800.0
    #    },
    #    "description": "Flatshare (WG) search with price constraint"
    # },
    # {
    #    "query": "Studio with good public transport under 1200",
    >>>>>> > rag-score-bug-fix
    #    "expected_filters": {
    #        "apt_type": "Studio",
    #        "price__lte": 1200.0,
    #         "district_features_positive": [
    #             "public transport hub",
    << << << < HEAD
    #             "sbahn hub"
    #         ]
    #    },
    == == == =
    #            "sbahn hub"
    #        ]
    #     },
    >>>>>> > rag-score-bug-fix
    #     "description": "Public transport requirement"
    # },
]


def run_retrieval_tests():
    """
    Execute a suite of retrieval tests against the ApartmentRetriever.

    For each test case, this function:
    - Executes a natural language query
    - Measures query latency
    - Prints top-k results with key metadata
    - Highlights violations of expected negative filters
    """

    # Initialize retriever with Elasticsearch endpoint and feature embeddings
    retriever = ApartmentRetriever(
        es_host="http://localhost:9200",
        feature_to_embedding=feature_to_embedding
    )

    print(f"\n{'=' * 80}")
    print("APARTMENT RETRIEVAL TESTS")
    print(f"{'=' * 80}")

    for i, test in enumerate(test_queries, 1):
        print(f"\n{'=' * 80}")
        print(f"Test {i}: {test['description']}")
        print(f"{'=' * 80}")
        print(f"Query: '{test['query']}'")

        print("\nExpected filters:")
        for key, value in test["expected_filters"].items():
            print(f"  - {key}: {value}")

        # Execute retrieval and measure runtime
        start_time = time.time()
        try:
            results = retriever.retrieve(
                query=test["query"],
                k=5
            )
            elapsed = time.time() - start_time

            print(f"\n⏱️  Time: {elapsed:.3f}s")
            print(f"📊 Results found: {len(results)}")

            if results:
                print(f"\n{'─' * 80}")
                print("TOP 3 RESULTS:")
                print(f"{'─' * 80}")

                for j, result in enumerate(results[:3], 1):
                    print(f"\n[{j}] Apartment ID: {result['apartment_id']}")
                    print(f"    Score: {result['score']:.4f}")
                    print(
                        f"    💰 Price: {result['price']} EUR | "
                        f"🛏️  Rooms: {result['rooms']} | "
                        f"📐 Size: {result['size']} sqm"
                    )
                    print(
                        f"    📍 District: {result.get('district', 'N/A')} | "
                        f"Neighborhood: {result.get('neighborhood', 'N/A')}"
                    )

                    # Display district features (truncated)
                    features = result.get("district_features", [])
                    if features:
                        print(f"    ✨ Features ({len(features)}):")
                        for feat in features[:15]:
                            print(f"       • {feat}")

                    # Validate absence of blocked (negative) features
                    if "district_features_negative" in test["expected_filters"]:
                        blocked = test["expected_filters"]["district_features_negative"]
                        found = [f for f in features if f in blocked]
                        if found:
                            print(
                                f"    ⚠️  WARNING: Negative features found: {found}")
                        else:
                            print("    ✅ No blocked features present")

                    # Preview the generated RAG text
                    print(f"    📝 Text: {result['text'][:120]}...")

            else:
                print("\n❌ No results found")

        except Exception as e:
            print(f"\n❌ ERROR: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n{'=' * 80}")
    print("TESTS COMPLETED")
    print(f"{'=' * 80}\n")


if __name__ == "__main__":
    run_retrieval_tests()
