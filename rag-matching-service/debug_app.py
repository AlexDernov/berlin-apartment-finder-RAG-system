import streamlit as st
import sys
import os
from pathlib import Path

# ---------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------
st.set_page_config(
    page_title="Berlin Apartment Finder",
    page_icon="🏠",
    layout="wide"
)

st.title("🏠 Berlin Apartment Finder - DEBUG VERSION")
st.write("Wenn Sie das sehen, läuft die App grundsätzlich!")

# ---------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------
PROJECT_DIR = Path(__file__).parent
DATA_DIR = PROJECT_DIR / "data"
CONFIG_DIR = PROJECT_DIR / "config"

st.write(f"📁 Project directory: {PROJECT_DIR}")
st.write(f"📁 Data directory exists: {DATA_DIR.exists()}")
st.write(f"📁 Config directory exists: {CONFIG_DIR.exists()}")

if DATA_DIR.exists():
    files = list(DATA_DIR.iterdir())
    st.write(f"📄 Files in data: {[f.name for f in files]}")

# ---------------------------------------------------------------------
# Test imports
# ---------------------------------------------------------------------
st.write("---")
st.write("🔍 Testing imports...")

try:
    sys.path.insert(0, str(PROJECT_DIR))
    from src.retrievers import ApartmentRetriever
    st.success("✅ ApartmentRetriever imported successfully")
except Exception as e:
    st.error(f"❌ Failed to import ApartmentRetriever: {e}")

try:
    from scripts.response_generator import ResponseGenerator
    st.success("✅ ResponseGenerator imported successfully")
except Exception as e:
    st.error(f"❌ Failed to import ResponseGenerator: {e}")

# ---------------------------------------------------------------------
# Test Elasticsearch connection
# ---------------------------------------------------------------------
st.write("---")
st.write("🔍 Testing Elasticsearch connection...")

try:
    from elasticsearch import Elasticsearch
    es = Elasticsearch("http://localhost:9200")
    if es.ping():
        st.success("✅ Connected to Elasticsearch")
    else:
        st.error("❌ Cannot connect to Elasticsearch")
except Exception as e:
    st.error(f"❌ Elasticsearch error: {e}")

# ---------------------------------------------------------------------
# Test feature embeddings loading
# ---------------------------------------------------------------------
st.write("---")
st.write("🔍 Testing feature embeddings loading...")

embeddings_path = DATA_DIR / "feature_embeddings.json"
if embeddings_path.exists():
    try:
        import json
        with open(embeddings_path, "r", encoding="utf-8") as f:
            feature_to_embedding = json.load(f)
        st.success(f"✅ Loaded {len(feature_to_embedding)} feature embeddings")
    except Exception as e:
        st.error(f"❌ Failed to load embeddings: {e}")
else:
    st.error(f"❌ Embeddings file not found at {embeddings_path}")
