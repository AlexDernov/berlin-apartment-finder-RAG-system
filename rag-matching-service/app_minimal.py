"""
Streamlit Web Interface for Apartment Search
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
st.write("Finden Sie Ihre Traumwohnung in Berlin mit natürlicher Sprachsuche!")

# ---------------------------------------------------------------------
# Load feature embeddings
# ---------------------------------------------------------------------


@st.cache_resource
def load_feature_embeddings():
    """Load precomputed feature embeddings."""
    data_dir = Path(__file__).parent / "data"
    embeddings_path = data_dir / "feature_embeddings.json"

    with open(embeddings_path, "r", encoding="utf-8") as f:
        return json.load(f)

# ---------------------------------------------------------------------
# Initialize components
# ---------------------------------------------------------------------


@st.cache_resource
def init_retriever(feature_to_embedding):
    """Initialize the apartment retriever."""
    return ApartmentRetriever(
        es_host="http://localhost:9200",
        feature_to_embedding=feature_to_embedding,
        config_path="config"
    )


@st.cache_resource
def init_response_generator():
    """Initialize the response generator."""
    return ResponseGenerator()


# ---------------------------------------------------------------------
# Load data and initialize
# ---------------------------------------------------------------------
with st.spinner("Lade Komponenten..."):
    feature_to_embedding = load_feature_embeddings()
    retriever = init_retriever(feature_to_embedding)
    response_gen = init_response_generator()
    st.success("✅ Alle Komponenten geladen!")

# ---------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------
with st.sidebar:
    st.header("⚙️ Einstellungen")
    num_results = st.slider("Anzahl Ergebnisse",
                            min_value=5, max_value=20, value=10)

    st.header("📊 Optionale Filter")
    with st.expander("Filter erweitern"):
        min_price = st.number_input(
            "Min Preis (€)", min_value=0, value=0, step=100)
        max_price = st.number_input(
            "Max Preis (€)", min_value=0, value=3000, step=100)
        min_rooms = st.number_input(
            "Min Zimmer", min_value=0.0, value=0.0, step=0.5)
        min_size = st.number_input(
            "Min Größe (qm)", min_value=0, value=0, step=10)

    st.header("🎨 Darstellung")
    # LLM-Option deaktiviert da Ollama nicht läuft
    st.info("💡 LLM-Beschreibungen deaktiviert (Ollama nicht verfügbar)")
    use_llm = False
    show_map = st.checkbox("Karte anzeigen", value=True)

# ---------------------------------------------------------------------
# Main search interface
# ---------------------------------------------------------------------
query = st.text_input(
    "🔍 Ihre Suchanfrage",
    placeholder="z.B. '2-Zimmer Wohnung in Prenzlauer Berg mit guter Verkehrsanbindung unter 1500€'",
    key="search_query"
)

# Search button
col1, col2, col3 = st.columns([1, 1, 3])
with col1:
    search_button = st.button(
        "🔍 Suchen", type="primary", use_container_width=True)
with col2:
    clear_button = st.button("🗑️ Löschen", use_container_width=True)

# Clear results if requested
if clear_button:
    st.session_state['results'] = None
    st.rerun()

# ---------------------------------------------------------------------
# Execute search
# ---------------------------------------------------------------------
if search_button and query:
    with st.spinner("🔍 Suche läuft..."):
        # Sidebar-Filter NUR anwenden, wenn sie vom User explizit geändert wurden
        filters = {}

        # Max-Preis: Nur anwenden, wenn NICHT der Standardwert 3000
        if max_price != 3000:
            filters["price__lte"] = max_price
            st.sidebar.info(f"💰 Max-Preis: {max_price}€")

        # Min-Preis: Nur anwenden, wenn > 0
        if min_price > 0:
            filters["price__gte"] = min_price
            st.sidebar.info(f"💰 Min-Preis: {min_price}€")

        # Min Zimmer: Nur anwenden, wenn > 0
        if min_rooms > 0:
            filters["rooms"] = min_rooms
            st.sidebar.info(f"🛏️ Min Zimmer: {min_rooms}")

        # Min Größe: Nur anwenden, wenn > 0
        if min_size > 0:
            filters["size__gte"] = min_size
            st.sidebar.info(f"📐 Min Größe: {min_size}qm")

        # WICHTIG: Debug-Ausgabe der Query
        st.sidebar.write("---")
        st.sidebar.write("**🔍 Query:**")
        st.sidebar.write(f"_{query}_")

        # Execute search
        results = retriever.retrieve(
            query=query, k=num_results, filters=filters)

        # Store in session state
        st.session_state['results'] = results

        # Debug: Zeige alle gefundenen Stadtteile
        if results:
            neighborhoods = [r.get('neighborhood', 'Unknown') for r in results]
            st.sidebar.write("**📊 Gefundene Stadtteile:**")
            st.sidebar.write(neighborhoods)

# ---------------------------------------------------------------------
# Display results - NEUES LAYOUT
# ---------------------------------------------------------------------
if 'results' in st.session_state and st.session_state['results']:
    results = st.session_state['results']

    st.success(f"✅ {len(results)} Wohnungen gefunden!")

    # Karte OBERHALB der Ergebnisse (volle Breite)
    if show_map:
        st.subheader("🗺️ Wohnungslage in Berlin")

        # Prepare map data
        map_data = []
        for apt in results:
            geo = apt.get('geo')
            if geo and 'lat' in geo and 'lon' in geo:
                # Bestimme Farbe basierend auf Score (je höher der Score, desto intensiver die Farbe)
                score = apt.get('score', 0.5)
                # Rot-Ton: höherer Score = intensiveres Rot
                red_intensity = min(255, int(150 + (score * 100)))

                map_data.append({
                    'lat': geo['lat'],
                    'lon': geo['lon'],
                    'price': apt.get('price', 0),
                    'rooms': apt.get('rooms', 0),
                    'neighborhood': apt.get('neighborhood', ''),
                    'district': apt.get('district', ''),
                    'score': score,
                    'color': [red_intensity, 50, 50, 160],
                    'tooltip': f"💰 {apt.get('price', 'N/A')}€\n🛏️ {apt.get('rooms', 'N/A')} Zi\n📍 {apt.get('neighborhood', '')}\n📊 Score: {score:.3f}"
                })

        if map_data:
            df = pd.DataFrame(map_data)

            # Berechne Kartenmittelpunkt (Zentrum von Berlin)
            view_state = pdk.ViewState(
                latitude=52.5200,
                longitude=13.4050,
                zoom=10,
                pitch=0,
                bearing=0
            )

            # Layer mit farbigen Punkten
            layer = pdk.Layer(
                'ScatterplotLayer',
                data=df,
                get_position='[lon, lat]',
                get_color='color',
                get_radius=300,
                pickable=True,
                auto_highlight=True,
                radius_scale=1,
                radius_min_pixels=5,
                radius_max_pixels=50
            )

            # Karte rendern
            deck = pdk.Deck(
                layers=[layer],
                initial_view_state=view_state,
                tooltip={"text": "{tooltip}"},
                map_style='light'
            )

            st.pydeck_chart(deck, height=500, use_container_width=True)
            st.caption(
                f"📍 {len(map_data)} Wohnungen auf der Karte (je intensiver rot, desto höher der Score)")
        else:
            st.info("Keine Geodaten für diese Wohnungen verfügbar")

        st.markdown("---")

    # Ergebnisse in zwei Spalten für bessere Lesbarkeit
    st.subheader("📋 Suchergebnisse")

    # Jede Wohnung als expandierbare Karte
    for i, apt in enumerate(results, 1):
        with st.expander(f"🏠 Wohnung {i}: {apt.get('apt_type', 'Wohnung')} in {apt.get('neighborhood', apt.get('district', 'Berlin'))} - Score: {apt.get('score', 0):.3f}"):
            col_left, col_right = st.columns([1, 2])

            with col_left:
                st.markdown(f"**💰 Preis:** {apt.get('price', 'N/A')} EUR")
                st.markdown(f"**🛏️ Zimmer:** {apt.get('rooms', 'N/A')}")
                st.markdown(f"**📐 Größe:** {apt.get('size', 'N/A')} qm")
                st.markdown(f"**🚪 Etage:** {apt.get('floor', 'N/A')}")
                st.markdown(f"**🏢 Typ:** {apt.get('apt_type', 'N/A')}")
                st.markdown(
                    f"**🔑 Erstbezug:** {apt.get('first_tenant', 'N/A')}")

            with col_right:
                st.markdown(f"**📍 Bezirk:** {apt.get('district', 'N/A')}")
                st.markdown(f"**🏘️ Kiez:** {apt.get('neighborhood', 'N/A')}")
                st.markdown(f"**📊 Score:** {apt.get('score', 0):.4f}")

                # Features als Tags
                features = apt.get('district_features', [])
                if features:
                    st.markdown("**✨ Features:**")
                    # Features in 3 Spalten anzeigen
                    feat_cols = st.columns(3)
                    # Max 12 Features anzeigen
                    for idx, feat in enumerate(features[:12]):
                        feat_cols[idx % 3].markdown(f"• {feat}")
                    if len(features) > 12:
                        st.markdown(f"*... und {len(features) - 12} weitere*")

            # Textbeschreibung
            st.markdown("**📝 Beschreibung:**")
            st.markdown(f">{apt.get('text', '')[:300]}...")

            # Apartment ID als kleine Fußnote
            st.caption(f"ID: {apt.get('apartment_id', '')[:30]}...")

elif 'results' in st.session_state and st.session_state['results'] == []:
    st.warning(
        "❌ Keine Wohnungen gefunden. Versuchen Sie es mit anderen Suchkriterien.")

# ---------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------
st.markdown("---")
st.markdown(
    "Built with ❤️ using Elasticsearch, Sentence Transformers, and Streamlit")
