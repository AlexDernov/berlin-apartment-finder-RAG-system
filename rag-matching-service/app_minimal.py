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
import requests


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
    """Initialize the response generator with llama3.2:3b only."""
    try:
        # Teste ob llama3.2:3b verfügbar ist
        import requests
        r = requests.get("http://localhost:11434/api/tags", timeout=2)
        if r.status_code == 200:
            models = r.json().get('models', [])
            phi_available = any('llama3.2:3b' in m['name'] for m in models)
            if phi_available:
                print("✅ llama3.2:3b gefunden")
            else:
                print("⚠️ llama3.2:3b nicht gefunden")
        else:
            print("⚠️ Ollama nicht erreichbar")
    except:
        print("⚠️ Ollama nicht erreichbar")

    # ResponseGenerator immer initialisieren (er hat Fallback)
    return ResponseGenerator(
        model="llama3.2:3b",
        ollama_host="http://localhost:11434"
    )


# ---------------------------------------------------------------------
# Load data and initialize
# ---------------------------------------------------------------------
with st.spinner("Lade Komponenten..."):
    feature_to_embedding = load_feature_embeddings()
    retriever = init_retriever(feature_to_embedding)
    response_gen = init_response_generator()
    st.success("✅ Alle Komponenten geladen!")
# ---------------------------------------------------------------------
# Debug: Ollama-Verbindung testen
# ---------------------------------------------------------------------
with st.expander("🔧 Debug: Ollama-Verbindung testen"):
    import requests
    try:
        # Teste die Verbindung zu Ollama
        r = requests.get("http://localhost:11434/api/tags", timeout=2)
        if r.status_code == 200:
            st.success("✅ Ollama-Server läuft und ist erreichbar!")
            models = r.json().get('models', [])
            if models:
                st.write(f"📦 Installierte Modelle:")
                for m in models:
                    st.write(f"   - {m['name']}")
                # Prüfe ob llama3.2:3b vorhanden ist
                if any('llama3.2:3b' in m['name'] for m in models):
                    st.success("✅ llama3.2:3b ist installiert!")
                else:
                    st.warning(
                        "⚠️ llama3.2:3b ist nicht installiert. Führe aus: ollama pull llama3.2:3b")
            else:
                st.warning(
                    "⚠️ Keine Modelle installiert. Führe aus: ollama pull llama3.2:3b")
        else:
            st.warning(
                f"⚠️ Ollama-Server antwortet, aber mit Statuscode {r.status_code}")
    except requests.exceptions.ConnectionError:
        st.error("❌ Ollama-Server NICHT erreichbar!")
        st.code("""
So startest du Ollama:

1. Terminal öffnen
2. Ausführen: ollama serve
3. Neues Terminal öffnen
4. Ausführen: ollama pull llama3.2:3b
5. Streamlit-App neu starten
        """)
    except Exception as e:
        st.error(f"❌ Unerwarteter Fehler: {e}")
# ---------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------
with st.sidebar:
    st.header("⚙️ Einstellungen")
    num_results = st.slider("Anzahl Ergebnisse",
                            min_value=1, max_value=5, value=3)

    st.header("📊 Optionale Filter")
    with st.expander("Preis & Größe"):
        col1, col2 = st.columns(2)
        with col1:
            min_price = st.number_input(
                "Min Preis (€)", min_value=0, value=0, step=100)
        with col2:
            max_price = st.number_input(
                "Max Preis (€)", min_value=0, value=3000, step=100)

        min_rooms = st.number_input(
            "Min Zimmer", min_value=0.0, value=0.0, step=0.5)
        min_size = st.number_input(
            "Min Größe (qm)", min_value=0, value=0, step=10)

    # =================================================================
    # NEU: FLOOR FILTER
    # =================================================================
    with st.expander("Etagen-Filter"):
        st.caption("Sie können verschiedene Etagen-Optionen kombinieren:")

        floor_min = st.number_input("Min Etage", min_value=0, value=0, step=1)
        floor_max = st.number_input("Max Etage", min_value=0, value=20, step=1)

        st.markdown("---")
        floor_exact = st.number_input(
            "Exakte Etage (optional)", min_value=0, value=0, step=1)

        st.markdown("---")
        floor_special = st.selectbox(
            "Besondere Etage",
            options=["", "EG", "top", "Keller", "hochparterre", "souterrain"],
            index=0,
            help="Wählen Sie eine spezielle Etage wie Erdgeschoss oder Penthouse"
        )

        # Hilfetext
        st.caption("💡 Tipp: 'ab 3. OG' = Min Etage 3, 'bis 5. OG' = Max Etage 5")

    # =================================================================
    # NEU: BEZIRKS-FILTER (optional)
    # =================================================================
    with st.expander("Bezirks-Filter"):
        district_filter = st.text_input(
            "Bezirk (z.B. 'Mitte', 'Prenzlauer Berg')",
            placeholder="Optional eingeben",
            help="Dieser Filter ergänzt die Query, kann sie aber nicht überschreiben"
        )

    # =================================================================
    # NEU: GEO-FILTER (optional)
    # =================================================================
    with st.expander("Umkreis-Suche (experimentell)"):
        st.caption("Suche in der Nähe von Berliner Sehenswürdigkeiten")
        geo_location = st.selectbox(
            "Ort",
            options=["", "Alexanderplatz", "Hauptbahnhof", "Potsdamer Platz",
                     "Kurfürstendamm", "Brandenburger Tor", "Ostbahnhof",
                     "Zoologischer garten", "Südkreuz", "Gesundbrunnen", "Friedrichstraße",
                     "Reichstag", "East side gallery", "Tempelhofer feld", "Tiergarten", "Schloss charlottenburg"],
            index=0
        )
        if geo_location:
            geo_distance = st.slider(
                "Umkreis (km)", min_value=1, max_value=10, value=3)

    st.header("🎨 Darstellung")
    col_llm, col_map = st.columns(2)
    with col_llm:
        use_llm = st.checkbox("🤖 LLM nutzen", value=False,
                              help="Aktiviert KI-generierte Wohnungsbeschreibungen (dauert länger)")
    with col_map:
        show_map = st.checkbox("🗺️ Karte anzeigen", value=True)

# Info nur anzeigen wenn LLM aktiviert aber nicht verfügbar
if use_llm:
    st.caption("💡 LLM generiert persönliche Beschreibungen mit llama3.2:3b")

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
        "🔍 Suchen", type="primary", width='stretch')
with col2:
    clear_button = st.button("🗑️ Löschen", width='stretch')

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

        # =================================================================
        # PREIS-Filter
        # =================================================================
        if max_price != 3000:
            filters["price__lte"] = max_price
            st.sidebar.info(f"💰 Max-Preis: {max_price}€")
        if min_price > 0:
            filters["price__gte"] = min_price
            st.sidebar.info(f"💰 Min-Preis: {min_price}€")

        # =================================================================
        # ZIMMER-Filter
        # =================================================================
        if min_rooms > 0:
            filters["rooms"] = min_rooms
            st.sidebar.info(f"🛏️ Min Zimmer: {min_rooms}")

        # =================================================================
        # GRÖßEN-Filter
        # =================================================================
        if min_size > 0:
            filters["size__gte"] = min_size
            st.sidebar.info(f"📐 Min Größe: {min_size}qm")

        # =================================================================
        # NEU: FLOOR-Filter
        # =================================================================
        floor_filters_active = False
        if floor_min > 0:
            filters["floor_min"] = floor_min
            st.sidebar.info(f"🚪 Min Etage: {floor_min}")
            floor_filters_active = True
        if floor_max < 20:
            filters["floor_max"] = floor_max
            st.sidebar.info(f"🚪 Max Etage: {floor_max}")
            floor_filters_active = True
        if floor_exact > 0:
            filters["floor_exact"] = floor_exact
            st.sidebar.info(f"🚪 Exakte Etage: {floor_exact} ±1")
            floor_filters_active = True
        if floor_special:
            filters["floor"] = floor_special
            st.sidebar.info(f"🚪 Besondere Etage: {floor_special}")
            floor_filters_active = True

        if floor_filters_active:
            st.sidebar.caption("💡 Etagen-Filter aktiv")

        # =================================================================
        # NEU: BEZIRKS-Filter
        # =================================================================
        if district_filter:
            filters["district"] = district_filter
            st.sidebar.info(f"🗺️ Bezirk: {district_filter}")

        # =================================================================
        # NEU: GEO-Filter
        # =================================================================
        if geo_location:
            # Koordinaten für ausgewählte Orte
            geo_coords = {
                "Alexanderplatz": {"lat": 52.5219, "lon": 13.4133},
                "Hauptbahnhof": {"lat": 52.5250, "lon": 13.3694},
                "Potsdamer Platz": {"lat": 52.5095, "lon": 13.3765},
                "Kurfürstendamm": {"lat": 52.5034, "lon": 13.3296},
                "Brandenburger Tor": {"lat": 52.5163, "lon": 13.3777},
                "Ostbahnhof": {"lat": 52.5109, "lon": 13.4347},
                "Zoologischer garten": {"lat": 52.5072, "lon": 13.3326},
                "Südkreuz": {"lat": 52.4755, "lon": 13.3647},
                "Gesundbrunnen": {"lat": 52.5485, "lon": 13.3893},
                "Friedrichstraße": {"lat": 52.5202, "lon": 13.3873},
                "Reichstag": {"lat": 52.5186, "lon": 13.3762},
                "East side gallery": {"lat": 52.5051, "lon": 13.4387},
                "Tempelhofer feld": {"lat": 52.4739, "lon": 13.4033},
                "Tiergarten": {"lat": 52.5145, "lon": 13.3501},
                "Schloss charlottenburg": {"lat": 52.5206, "lon": 13.2956},
            }
            if geo_location in geo_coords:
                filters["geo_distance"] = {
                    "distance": f"{geo_distance}km",
                    "location": geo_coords[geo_location]
                }
                st.sidebar.info(
                    f"📍 Umkreis: {geo_distance}km um {geo_location}")

        # Debug-Ausgabe
        st.sidebar.write("---")
        st.sidebar.write("**🔍 Aktive Filter:**")
        if filters:
            for k, v in filters.items():
                st.sidebar.write(f"- {k}: {v}")
        else:
            st.sidebar.write("- Keine zusätzlichen Filter")

        st.sidebar.write("**🔍 Query:**")
        st.sidebar.write(f"_{query}_")

        # Execute search
        results = retriever.retrieve(
            query=query, k=num_results, filters=filters)

        # =================================================================
        # NEU: Feature-Targets aus dem Retriever holen
        # =================================================================
        target_features = None
        if hasattr(retriever, 'last_feature_weights') and retriever.last_feature_weights:
            target_features = list(retriever.last_feature_weights.keys())
            print(f"🎯 Target features for ranking: {target_features}")

        # Store in session state
        st.session_state['results'] = results
        st.session_state['target_features'] = target_features

        # LLM-Antwort zurücksetzen (wichtig bei neuer Suche)
        if 'llm_response' in st.session_state:
            del st.session_state['llm_response']

        # LLM NUR starten wenn Button aktiviert
        if use_llm and results:
            with st.spinner("🤖 Generiere persönliche Beschreibungen (dauert ~10-20 Sekunden)..."):
                try:
                    llm_response = response_gen.generate_response(
                        query=query,
                        results=results,
                        # Max 5 für LLM (spart Zeit)
                        max_results=min(num_results, 5),
                        include_llm=True,
                        target_features=target_features
                    )
                    st.session_state['llm_response'] = llm_response
                except Exception as e:
                    st.session_state['llm_response'] = None
                    st.warning(f"⚠️ LLM Fehler: {e}")

        # Debug: Zeige alle gefundenen Stadtteile
        if results:
            neighborhoods = [r.get('neighborhood', 'Unknown') for r in results]
            districts = [r.get('district', 'Unknown') for r in results]
            floors = [r.get('floor', 'Unknown') for r in results]

            st.sidebar.write("**📊 Gefundene Stadtteile:**")
            st.sidebar.write(neighborhoods)
            st.sidebar.write("**📊 Gefundene Bezirke:**")
            st.sidebar.write(districts)

            if floor_filters_active:
                st.sidebar.write("**📊 Gefundene Etagen:**")
                st.sidebar.write(floors)


# ---------------------------------------------------------------------
# Display results - NEUES LAYOUT mit LLM
# ---------------------------------------------------------------------
if 'results' in st.session_state and st.session_state['results']:
    results = st.session_state['results']
    target_features = st.session_state.get('target_features')

    st.success(f"✅ {len(results)} Wohnungen gefunden!")

    # LLM-generierte Beschreibung OBERHALB der Karte
    if use_llm and results:
        # Prüfe ob wir bereits eine LLM-Antwort in der Session haben
        if 'llm_response' not in st.session_state:
            with st.spinner("🤔 Generiere persönliche Beschreibungen (dauert ~10-20 Sekunden)..."):
                try:
                    llm_response = response_gen.generate_response(
                        query=query,
                        results=results,
                        max_results=min(num_results, 5),
                        include_llm=True,
                        target_features=target_features
                    )
                    st.session_state['llm_response'] = llm_response
                except Exception as e:
                    st.session_state['llm_response'] = None
                    st.warning(f"⚠️ LLM Fehler: {e}")

        # Zeige LLM-Antwort falls vorhanden
        if st.session_state.get('llm_response'):
            with st.container():
                st.markdown("---")
                st.subheader("🤖 Persönliche Zusammenfassung")
                st.markdown(st.session_state['llm_response'])
                st.caption("💡 Generiert mit lokalem LLM (llama3.2:3b)")
                st.markdown("---")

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
                red_intensity = max(255, int(150 + (score * 100)))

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

            # Zeige an, wie viele Wohnungen auf der Karte sind
            st.info(
                f"📍 {len(map_data)} von {len(results)} Wohnungen haben Geodaten und werden auf der Karte angezeigt.")

            # Berechne Kartenmittelpunkt (Zentrum von Berlin)
            view_state = pdk.ViewState(
                latitude=52.5200,
                longitude=13.4050,
                zoom=11,
                pitch=0,
                bearing=0
            )

            # Heatmap-Layer für bessere Visualisierung von Clustern
            heatmap_layer = pdk.Layer(
                'HeatmapLayer',
                data=df,
                get_position='[lon, lat]',
                get_weight='score',  # Score als Gewichtung
                aggregation='MEAN',
                radius_pixels=50,
                intensity=1,
                threshold=0.1
            )

            # Zusätzlich kleine Punkte für genaue Positionen
            scatter_layer = pdk.Layer(
                'ScatterplotLayer',
                data=df,
                get_position='[lon, lat]',
                get_color='[200, 30, 0, 200]',
                get_radius=100,
                pickable=True,
                auto_highlight=True
            )

            deck = pdk.Deck(
                layers=[heatmap_layer, scatter_layer],
                initial_view_state=view_state,
                tooltip={"text": "{tooltip}"},
                map_style='light'
            )

            st.pydeck_chart(deck, height=500, width='stretch')
            st.caption(
                f"📍 {len(map_data)} Wohnungen auf der Karte (je intensiver rot, desto höher der Score)")
        else:
            st.info("Keine Geodaten für diese Wohnungen verfügbar")

        st.markdown("---")

    # =================================================================
    # DETAILANSICHT NUR BEI BEDARF (z.B. als Expander)
    # =================================================================
    with st.expander("📋 Detaillierte Wohnungsliste", expanded=False):
        st.subheader("📋 Suchergebnisse im Detail")

        # Jede Wohnung als expandierbare Karte
        for i, apt in enumerate(results, 1):
            with st.expander(f"🏠 Wohnung {i}: {apt.get('apt_type', 'Wohnung')} in {apt.get('neighborhood', apt.get('district', 'Berlin'))} - Score: {apt.get('score', 0):.3f}"):
                col_left, col_right = st.columns([1, 2])

                with col_left:
                    st.markdown(f"**💰 Preis:** {apt.get('price', 'N/A')} EUR")
                    st.markdown(f"**🛏️ Zimmer:** {apt.get('rooms', 'N/A')}")
                    st.markdown(f"**📐 Größe:** {apt.get('size', 'N/A')} qm")
                    floor = apt.get('floor', 'N/A')
                    if floor in ['EG', 'top', 'penthouse']:
                        st.markdown(f"**🚪 Etage:** ⭐ **{floor}**")
                    else:
                        st.markdown(f"**🚪 Etage:** {floor}")
                    st.markdown(f"**🏢 Typ:** {apt.get('apt_type', 'N/A')}")
                    st.markdown(
                        f"**🔑 Erstbezug:** {apt.get('first_tenant', 'N/A')}")
                    st.markdown(
                        f"**🔑 Geodata:** {apt.get('geo', 'N/A')}")

                with col_right:
                    st.markdown(f"**✉️ Adress:** {apt.get('address', 'N/A')}")
                    st.markdown(f"**📍 Bezirk:** {apt.get('district', 'N/A')}")
                    st.markdown(f"**📊 Score:** {apt.get('score', 0):.4f}")

                    # Features als Tags
                    features = apt.get('district_features', [])
                    if features:
                        st.markdown("**✨ District characteristics:**")
                        # Features in 3 Spalten anzeigen
                        feat_cols = st.columns(3)
                        # Max 12 Features anzeigen
                        for idx, feat in enumerate(features[:20]):
                            feat_cols[idx % 3].markdown(f"• {feat}")
                        if len(features) > 20:
                            st.markdown(
                                f"*... und {len(features) - 20} weitere*")


elif 'results' in st.session_state and st.session_state['results'] == []:
    st.warning(
        "❌ Keine Wohnungen gefunden. Versuchen Sie es mit anderen Suchkriterien.")

# ---------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------
st.markdown("---")
st.markdown(
    "Built with ❤️ using Elasticsearch, Sentence Transformers, and Streamlit")
