"""
Streamlit Web Interface for Apartment Search
Allows users to search for apartments and view results on an interactive map.
"""
from scripts.response_generator import ResponseGenerator
from src.retrievers import ApartmentRetriever
import streamlit as st
import pandas as pd
import pydeck as pdk
import json
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------
st.set_page_config(
    page_title="Berlin Apartment Finder",
    page_icon="🏠",
    layout="wide"
)

st.title("🏠 Berlin Apartment Finder")
st.write("App wird geladen...")

# ---------------------------------------------------------------------
# Debug information
# ---------------------------------------------------------------------
with st.expander("🔧 Debug Info"):
    st.write(f"Current directory: {os.getcwd()}")
    st.write(f"Python path: {sys.path}")

    # Check data directory
    data_dir = Path(__file__).parent / "data"
    st.write(f"Data directory: {data_dir}")
    st.write(f"Data directory exists: {data_dir.exists()}")

    if data_dir.exists():
        files = list(data_dir.iterdir())
        st.write(f"Files in data: {[f.name for f in files]}")

    # Check config directory
    config_dir = Path(__file__).parent / "config"
    st.write(f"Config directory: {config_dir}")
    st.write(f"Config directory exists: {config_dir.exists()}")

# ---------------------------------------------------------------------
# Load feature embeddings
# ---------------------------------------------------------------------


@st.cache_resource
def load_feature_embeddings():
    """Load precomputed feature embeddings."""
    data_dir = Path(__file__).parent / "data"
    embeddings_path = data_dir / "feature_embeddings.json"

    st.write(f"🔍 Looking for embeddings at: {embeddings_path}")

    if not embeddings_path.exists():
        st.error(f"❌ Feature embeddings not found at {embeddings_path}")
        if data_dir.exists():
            files = [f.name for f in data_dir.iterdir()]
            st.info(f"Available files: {files}")
        return {}

    try:
        with open(embeddings_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            st.success(f"✅ Loaded {len(data)} feature embeddings")
            return data
    except Exception as e:
        st.error(f"❌ Error loading embeddings: {e}")
        return {}

# ---------------------------------------------------------------------
# Initialize components
# ---------------------------------------------------------------------


@st.cache_resource
def init_retriever(feature_to_embedding):
    """Initialize the apartment retriever."""
    from elasticsearch import Elasticsearch

    # Test Elasticsearch connection
    try:
        es_test = Elasticsearch("http://localhost:9200")
        if es_test.ping():
            st.success("✅ Connected to Elasticsearch")
        else:
            st.error("❌ Cannot connect to Elasticsearch at http://localhost:9200")
            st.info("💡 Start Elasticsearch: docker start elasticsearch")
            return None
    except Exception as e:
        st.error(f"❌ Elasticsearch connection error: {e}")
        return None

    try:
        retriever = ApartmentRetriever(
            es_host="http://localhost:9200",
            feature_to_embedding=feature_to_embedding,
            config_path="config"
        )
        st.success("✅ ApartmentRetriever initialized")
        return retriever
    except Exception as e:
        st.error(f"❌ Error initializing retriever: {e}")
        return None


@st.cache_resource
def init_response_generator():
    """Initialize the response generator."""
    try:
        generator = ResponseGenerator()
        st.success("✅ ResponseGenerator initialized")
        return generator
    except Exception as e:
        st.warning(f"⚠️ ResponseGenerator not available: {e}")
        return None


# ---------------------------------------------------------------------
# Load data and initialize
# ---------------------------------------------------------------------
st.write("---")
st.write("📦 Loading components...")

feature_to_embedding = load_feature_embeddings()

if feature_to_embedding:
    retriever = init_retriever(feature_to_embedding)
else:
    retriever = None
    st.error("❌ Cannot proceed without feature embeddings")

response_gen = init_response_generator()

# ---------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------
with st.sidebar:
    st.title("🏠 Berlin Apartment Finder")
    st.markdown(
        "Finden Sie Ihre Traumwohnung in Berlin mit natürlicher Sprachsuche.")

    if not retriever:
        st.error("⚠️ Retriever not initialized")

    st.header("⚙️ Einstellungen")
    num_results = st.slider("Anzahl Ergebnisse",
                            min_value=5, max_value=20, value=10)

    st.header("📊 Filter")
    with st.expander("Optionale Filter"):
        min_price = st.number_input(
            "Min Preis (€)", min_value=0, value=0, step=100)
        max_price = st.number_input(
            "Max Preis (€)", min_value=0, value=3000, step=100)
        min_rooms = st.number_input(
            "Min Zimmer", min_value=0.0, value=0.0, step=0.5)
        min_size = st.number_input(
            "Min Größe (qm)", min_value=0, value=0, step=10)

    st.header("🎨 Darstellung")
    use_llm = st.checkbox("LLM für Beschreibungen nutzen", value=False)
    show_map = st.checkbox("Karte anzeigen", value=True)

# ---------------------------------------------------------------------
# Main search interface
# ---------------------------------------------------------------------
st.title("🔍 Apartment-Suche")

if not retriever:
    st.error("❌ ApartmentRetriever not initialized. Cannot perform search.")
    st.stop()

query = st.text_input(
    "Ihre Suchanfrage",
    placeholder="z.B. '2-Zimmer Wohnung in Prenzlauer Berg mit guter Verkehrsanbindung unter 1500€'",
    key="search_query"
)

# Search button
col1, col2 = st.columns([1, 5])
with col1:
    search_button = st.button("Suchen", type="primary",
                              use_container_width=True)

# ---------------------------------------------------------------------
# Execute search
# ---------------------------------------------------------------------
if search_button and query:
    with st.spinner("🔍 Suche läuft..."):
        # Build filters from sidebar
        filters = {}
        if min_price > 0:
            filters["price__gte"] = min_price
        if max_price > 0:
            filters["price__lte"] = max_price
        if min_rooms > 0:
            filters["rooms"] = min_rooms
        if min_size > 0:
            filters["size__gte"] = min_size

        st.write(f"📋 Filters: {filters}")

        try:
            # Execute search
            results = retriever.retrieve(
                query=query, k=num_results, filters=filters)
            st.write(f"📊 Found {len(results)} results")

            # Display results
            if results:
                st.success(f"✅ {len(results)} Wohnungen gefunden!")

                # Create two columns for results and map
                col_results, col_map = st.columns([3, 2])

                with col_results:
                    # Generate response
                    if use_llm and response_gen:
                        response = response_gen.generate_response(
                            query, results, include_llm=True)
                        st.markdown(response)
                    else:
                        response = response_gen.format_detailed(results, query)
                        st.markdown(response)

                with col_map:
                    if show_map:
                        st.subheader("🗺️ Wohnungslage")

                        # Prepare map data
                        map_data = []
                        for apt in results:
                            geo = apt.get('geo')
                            if geo and 'lat' in geo and 'lon' in geo:
                                map_data.append({
                                    'lat': geo['lat'],
                                    'lon': geo['lon'],
                                    'price': apt.get('price', 0),
                                    'rooms': apt.get('rooms', 0),
                                    'neighborhood': apt.get('neighborhood', ''),
                                    'district': apt.get('district', ''),
                                    'tooltip': f"{apt.get('price', 'N/A')}€ - {apt.get('rooms', 'N/A')} Zi"
                                })

                        if map_data:
                            df = pd.DataFrame(map_data)

                            # Create map layer
                            layer = pdk.Layer(
                                'ScatterplotLayer',
                                data=df,
                                get_position='[lon, lat]',
                                get_color='[200, 30, 0, 160]',
                                get_radius='200',
                                pickable=True,
                                auto_highlight=True
                            )

                            # Set view to Berlin center
                            view_state = pdk.ViewState(
                                latitude=52.5200,
                                longitude=13.4050,
                                zoom=10,
                                pitch=0
                            )

                            # Render map
                            r = pdk.Deck(
                                layers=[layer],
                                initial_view_state=view_state,
                                tooltip={
                                    "text": "💰 {price}€\n🛏️ {rooms} Zi\n📍 {neighborhood}, {district}"}
                            )

                            st.pydeck_chart(r)

                            # Show stats
                            st.caption(
                                f"📍 {len(map_data)} Wohnungen auf der Karte")
                        else:
                            st.info(
                                "Keine Geodaten für diese Wohnungen verfügbar")
            else:
                st.warning(
                    "❌ Keine Wohnungen gefunden. Versuchen Sie es mit anderen Suchkriterien.")

        except Exception as e:
            st.error(f"❌ Search error: {e}")
            import traceback
            st.code(traceback.format_exc())

# Footer
st.markdown("---")
st.markdown(
    "Built with ❤️ using Elasticsearch, Sentence Transformers, and Streamlit")
