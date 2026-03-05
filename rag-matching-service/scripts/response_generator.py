"""
LLM Response Generator for Apartment Search Results.

This module formats retrieved apartment results into natural language responses
using a local LLM via Ollama. It provides both LLM-powered detailed descriptions
and a simple fallback formatter.

The output format is designed to be user-friendly and matches the detailed
output style of test_retriever.py, with all apartment parameters and features.
"""
from typing import List, Dict, Any, Optional
import requests
import json
import time
import re
from functools import lru_cache


class ResponseGenerator:
    """
    Generates user-friendly apartment descriptions using a local LLM via Ollama.

    Takes ranked search results and formats them into readable,
    personalized apartment listings based on the original query.
    Matches the detailed output format of test_retriever.py.
    """

    def __init__(self, model: str = "llama3.2:3b", ollama_host: str = "http://localhost:11434"):
        """
        Initialize the ResponseGenerator with Ollama configuration.

        Args:
            model: Ollama model to use (llama3.2:3b, llama3.2:1b, mistral:7b, etc.)
            ollama_host: Ollama API endpoint
        """
        self.model = model
        self.ollama_host = ollama_host
        self.api_url = f"{ollama_host}/api/generate"
        self.last_target_features = []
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
                    print(
                        f"⚠️ Model {self.model} not found. Pull it with: ollama pull {self.model}")
            else:
                print("⚠️ Ollama not responding. Is it running?")
        except:
            print("⚠️ Cannot connect to Ollama. Run: ollama serve")

    @lru_cache(maxsize=32)
    def _generate_cache_key(self, query: str, result_ids: str) -> str:
        """Generate cache key from query and result IDs."""
        return f"{query}:{result_ids}"

    def generate_response(
        self,
        query: str,
        results: List[Dict[str, Any]],
        max_results: int = 10,
        include_llm: bool = True,
        target_features: Optional[List[str]] = None
    ) -> str:
        """
        Generate a natural language response with apartment listings.

        Args:
            query: Original user search query
            results: Ranked apartment results from retriever (already scored and sorted)
            max_results: Maximum number of apartments to include
            include_llm: Whether to use LLM for enhanced descriptions (falls back to simple formatter if False)

        Returns:
            str: Formatted response with apartment descriptions, matching test_retriever.py style
        """
        if not results:
            return self._format_no_results(query)

        self.last_target_features = target_features or []
        # Take top results (already ranked by score from retriever)
        top_results = results[:max_results]

        if include_llm:
            try:
                # Prüfe ob Ollama verfügbar ist
                if not self._is_ollama_available():
                    print("⚠️ Ollama nicht verfügbar, verwende Fallback-Formatter")
                    return self.format_detailed(top_results, query)

                # LLM versuchen
                prompt = self._build_llm_prompt(
                    query, top_results)
                response = self._call_ollama(prompt)
                return response
            except Exception as e:
                print(f"⚠️ LLM Fehler: {e}, verwende Fallback-Formatter")
                return self.format_detailed(top_results, query)
        else:
            return self.format_detailed(top_results, query)

    def _is_ollama_available(self) -> bool:
        """Check if Ollama is available."""
        try:
            response = requests.get(f"{self.ollama_host}/api/tags", timeout=2)
            return response.status_code == 200
        except:
            return False

    def _build_llm_prompt(self, query: str, results: List[Dict[str, Any]]) -> str:
        FEATURE_TRANSLATIONS = {
            'high sport coverage': 'gutes Sportangebot',
            'low sport coverage': 'wenig Sportangebot',
            'gyms accessible': 'Fitnessstudios erreichbar',
            'pools accessible': 'Schwimmbäder erreichbar',
            'various sport activities': 'vielfältige Sportmöglichkeiten',
            'many cafes': 'viele Cafés',
            'dining and drinks hub': 'gutes Restaurant- und Barangebot',
            'good venue selection': 'gute Auswahl an Locations',
            'active nightlife': 'aktives Nachtleben',
            'many evening venues': 'viele Abendlokale',
            'many late venues': 'viele Spätlokale',
            'many bars': 'viele Bars',
            'public transport hub': 'gute ÖPNV-Anbindung',
            'high public transport hub': 'sehr gute ÖPNV-Anbindung',
            'low public transport hub': 'schlechte ÖPNV-Anbindung',
            'sbahn hub': 'S-Bahn-Anbindung',
            'uban hub': 'U-Bahn-Anbindung',
            'bus tram hub': 'Bus/Tram-Anbindung',
            'high bike infrastructure': 'gute Fahrradinfrastruktur',
            'very high bike infrastructure': 'sehr gute Fahrradinfrastruktur',
            'medium bike infrastructure': 'mittelmäßige Fahrradinfrastruktur',
            'low bike infrastructure': 'schlechte Fahrradinfrastruktur',
            'low crime rate': 'niedrige Kriminalitätsrate',
            'safe streets': 'sichere Straßen',
            'security': 'gute Sicherheitslage',
            'strong pediatric care': 'gute Kinderarztversorgung',
            'kindergartens': 'Kindergärten in der Nähe',
            'schools nearby': 'Schulen in der Nähe',
            'culture hub': 'kulturelles Angebot',
            'art district': 'Kunstviertel',
            'music district': 'Musikviertel',
            'highly convenient': 'sehr gute Nahversorgung',
            'daily convenience': 'gute Nahversorgung',
            'shopping destination': 'Einkaufsmöglichkeiten',
            'commercial hotspot': 'lebhaftes Geschäftsviertel',
            'high hospital density': 'viele Krankenhäuser',
            'full spectrum healthcare': 'umfassende Gesundheitsversorgung',
            'many pharmacies': 'viele Apotheken',
            'specialist hub': 'Fachärzte verfügbar',
            'sunday pharmacy access': 'Sonntagsapotheke',
            'core primary care hub': 'gute Grundversorgung',
            'many dental clinics': 'viele Zahnarztpraxen',
            'strong primary adult care': 'gute Erwachsenenmedizin',
        }
        target_features = self.last_target_features if hasattr(
            self, 'last_target_features') else []
        target_features_str = ", ".join(
            FEATURE_TRANSLATIONS.get(f, f) for f in target_features
        ) if target_features else "keine spezifischen"

        apartments_text = ""
        for i, apt in enumerate(results, 1):
            apt_features = apt.get('district_features', [])

            matched = [FEATURE_TRANSLATIONS.get(
                f, f) for f in target_features if f in apt_features]
            missing = [FEATURE_TRANSLATIONS.get(
                f, f) for f in target_features if f not in apt_features]
            unwanted = [FEATURE_TRANSLATIONS.get(f, f) for f in apt_features if f in [
                'active nightlife', 'many bars', 'many late venues',
                'low public transport hub', 'low sport coverage',
                'low bike infrastructure'
            ]]
            all_features_translated = [
                FEATURE_TRANSLATIONS.get(f, f) for f in apt_features]

            match_lines = ""
            if matched:
                match_lines += f"✅ Vorhanden: {', '.join(matched)}\n    "
            if missing:
                match_lines += f"❌ Fehlt: {', '.join(missing)}\n    "
            if unwanted:
                match_lines += f"⚠️  Achtung: {', '.join(unwanted)}\n    "

            apartments_text += f"""
    ---
    🏠 WOHNUNG {i}: {apt.get('apt_type', 'Wohnung')} in {apt.get('neighborhood', apt.get('district', 'N/A'))}

        📋 Eckdaten:
        • Preis:     {apt.get('price')} EUR/Monat
        • Zimmer:    {apt.get('rooms')}
        • Größe:     {apt.get('size')} m²
        • Etage:     {apt.get('floor', 'N/A')}
        • Typ:       {apt.get('apt_type', 'N/A')}
        • Erstbezug: {'Ja' if apt.get('first_tenant') == 'yes' else 'Nein'}
        • Lage:      {apt.get('neighborhood', 'N/A')}, {apt.get('district', 'N/A')}

        🏘️ Merkmale der Gegend:
        Alle: {', '.join(all_features_translated)}
        {match_lines}
        📝 Beschreibung:
        {apt.get('text', '')[:400]}
    """

        prompt = f"""Du bist ein freundlicher und ehrlicher Berliner Wohnungsassistent.
    Antworte ausschließlich auf Deutsch. Übersetze keine englischen Begriffe - nutze nur die deutschen Bezeichnungen die bereits in den Merkmalen stehen.

    SUCHANFRAGE: "{query}"
    GEWÜNSCHTE MERKMALE: {target_features_str}

    GEFUNDENE WOHNUNGEN:
    {apartments_text}

    STRIKTE REGELN:
    - Verwende NUR die deutschen Merkmalsbezeichnungen aus den Wohnungsdaten
    - Erfinde KEINE Eigenschaften
    - Kommentiere nicht die Zimmeranzahl außer der User hat explizit danach gefragt
    - Spekuliere nicht über die Gegend über die gelisteten Merkmale hinaus

    ANWEISUNGEN:
    - Für jede Wohnung: 3-5 Sätze die erklären ob die GEWÜNSCHTEN MERKMALE vorhanden sind
    - Beschreibe kurz die Wohnung selbst basierend auf der Beschreibung, denke bitte nichts dazu aus.
    - Konzentriere dich dabei auf den positiven Merkmalen der Wohnung und der Gegend.
    - Erwähne ✅ vorhandene gewünschte Merkmale positiv
    - Erwähne ❌ fehlende gewünschte Merkmale ehrlich, also nur, wenn es deren Anbwesencheit in den Merkmalen erwähnt wurde, sonst, kanns du sagen, das die Informationen darüber fehlen.
    - Erwähne ⚠️ negative Merkmale falls vorhanden

    FORMAT:
    ## 🔍 Zusammenfassung
    [2-3 Sätze: Wie viele Wohnungen gefunden, haben sie die gewünschten Merkmale?]

    ## 🏠 Wohnung 1: [Typ] in [Kiez]
    **[Preis] EUR | [Zimmer] Zi | [Größe] m² | Etage [X]**
    [3-5 Sätze Bewertung]

    ## 🏠 Wohnung 2: ...

    ## 💡 Empfehlung
    [1-2 Sätze: Welche Wohnung empfehlen basierend auf den Merkmalen]
    """
        return prompt

    '''
    def _build_llm_prompt(self, query: str, results: List[Dict[str, Any]]) -> str:
        """
        Build a detailed prompt for the LLM to generate apartment descriptions.

        The prompt includes all apartment details in a structured format,
        similar to how test_retriever.py displays results.
        """
        prompt = f"""Du bist ein hilfreicher Wohnungsvermittler in Berlin. 
        Der Nutzer sucht mit folgender Anfrage: "{query}"

        Hier sind die top {len(results)} passenden Wohnungen, sortiert nach Relevanz (höchster Score zuerst):

        """
        for i, apt in enumerate(results, 1):
            features = apt.get('district_features', [])
            features_str = '\n         • '.join(
                features[:10]) if features else 'Keine besonderen Merkmale'

            prompt += f"""
--- WOHNUNG {i} (Relevanz-Score: {apt.get('score', 0):.4f}) ---
🏠 Apartment ID: {apt['apartment_id'][:20]}...
💰 Preis: {apt.get('price', 'N/A')} EUR
🛏️  Zimmer: {apt.get('rooms', 'N/A')}
📐 Größe: {apt.get('size', 'N/A')} qm
📍 Bezirk: {apt.get('district', 'N/A')}
🏘️ Kiez: {apt.get('neighborhood', 'N/A')}
🚪 Etage: {apt.get('floor', 'N/A')}
🏢 Wohnungstyp: {apt.get('apt_type', 'N/A')}
🔑 Erstbezug: {apt.get('first_tenant', 'N/A')}

Besondere Merkmale ({len(features)}):
         • {features_str}

Beschreibung:
{apt.get('text', '')[:200]}...

"""

        prompt += """Erstelle eine freundliche, hilfreiche Antwort für den Nutzer:

1. Beginne mit einer kurzen Zusammenfassung der Suchergebnisse (Anzahl gefundener Wohnungen, durchschnittlicher Preis, etc.)
2. Liste jede Wohnung übersichtlich auf, mit Emojis für die wichtigsten Details
3. Erkläre kurz, warum jede Wohnung zur Suchanfrage passt (z.B. "Diese Wohnung hat die gewünschte Kultur-Nähe" oder "Gute Verkehrsanbindung vorhanden")
4. Betone besonders die Merkmale, die der Nutzer gesucht hat
5. Füge am Ende einen hilfreichen Tipp hinzu, falls die Suchergebnisse nicht optimal sind

Formatiere die Antwort klar und einladend mit Absätzen zwischen den Wohnungen."""

        return prompt
        """

        target_features = self.last_target_features if hasattr(
            self, 'last_target_features') else []
        target_features_str = ", ".join(
            target_features) if target_features else "keine spezifischen"
        prompt = f"""
        Du bist ein sachlicher Wohnungsassistent in Berlin.
        Der Nutzer sucht mit folgender Anfrage: "{query}"
        Besonders gewünschte Merkmale: {target_features_str}

        Du darfst AUSSCHLIESSLICH Informationen verwenden, die explizit in den Daten stehen.
        Erkläre für jede Wohnung, warum sie zur Suchanfrage passt - besonders in Bezug auf die gewünschten Merkmale.
        Wenn gewünschte Merkmale nicht vorhanden sind, erwähne das ehrlich.
        Wenn gegenteilige Merkmale vorhanden sind (z.B. "low public transport hub" statt "high"), erwähne auch das.

        USER QUERY:
        "{query}"

        DATEN:
        """

        for i, apt in enumerate(results, 1):
            # Prüfe ob die Wohnung die gewünschten Features hat
            apt_features = apt.get('district_features', [])
            feature_matches = []
            opposite_matches = []

            if target_features:
                for target in target_features:
                    if target in apt_features:
                        feature_matches.append(f"✓ {target}")
                    # Prüfe auf gegenteilige Features
                    elif target.startswith('high ') and f"low {target[5:]}" in apt_features:
                        opposite_matches.append(
                            f"✗ {target} (nur niedrig vorhanden)")
                    elif target.startswith('low ') and f"high {target[4:]}" in apt_features:
                        opposite_matches.append(
                            f"✗ {target} (hoch statt niedrig)")

            feature_match_text = ""
            if feature_matches:
                feature_match_text += "      Vorhanden:\n      " + \
                    "\n      ".join(feature_matches) + "\n"
            if opposite_matches:
                feature_match_text += "      Gegenteile:\n      " + \
                    "\n      ".join(opposite_matches) + "\n"
            if not feature_matches and not opposite_matches:
                feature_match_text = "      Keine der gewünschten Merkmale"
            prompt += f"""
    WOHNUNG {i}:
    Preis: {apt.get('price')}
    Zimmer: {apt.get('rooms')}
    Größe: {apt.get('size')}
    Adresse:{apt.get('address')}
    Bezirk: {apt.get('district')}
    Kiez: {apt.get('neighborhood')}
    Etage: {apt.get('floor')}
    Typ: {apt.get('apt_type')}
    Erstbezug: {apt.get('first_tenant')}
    Features: {apt.get('district_features', [])}
    Text: {apt.get('text', '')[:300]}
    """

        prompt += """

    ANTWORTFORMAT:
        1. Beginne mit einer kurzen Zusammenfassung: Wie viele Wohnungen wurden gefunden? Passen sie zu den gewünschten Merkmalen?
        2. Für jede Wohnung:
           - Grunddaten (Preis, Zimmer, Größe, Lage)
           - Passt sie zu den gewünschten Merkmalen? Welche sind vorhanden?
           - Gibt es gegenteilige Merkmale (z.B. "low" statt "high")?
        3. Kurzer Tipp am Ende, falls die Suchergebnisse nicht optimal sind.

        Formatiere die Antwort klar und einladend mit Absätzen zwischen den Wohnungen.
        Verwende Emojis für die wichtigsten Details.
        Wichtig: Sei ehrlich wenn gewünschte Merkmale nicht vorhanden sind!
        """

        return prompt
    '''

    def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API with prompt."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.5,           # Sehr niedrig für konsistente, präzise Ausgaben
                "num_predict": 800,            # Weniger Tokens = kürzere Antworten
                # "top_k": 10,
                # "top_p": 0.3,                   # Niedriger für fokussiertere Ausgaben
                # "repeat_penalty": 1.3,          # Höhere Bestrafung für Wiederholungen
                # "num_ctx": 2048,

            }
        }

        try:
            start_time = time.time()
            response = requests.post(self.api_url, json=payload, timeout=120)
            elapsed = time.time() - start_time

            if response.status_code == 200:
                print(f"✅ LLM generiert in {elapsed:.2f} Sekunden")
                raw_response = response.json().get('response', '')

                # Post-Processing für bessere Ergebnisse
                # cleaned_response = self._clean_llm_output(raw_response)
                return raw_response
            else:
                error_msg = f"Fehler bei der LLM-Anfrage: {response.status_code}"
                print(error_msg)
                return error_msg
        except requests.exceptions.Timeout:
            print("⏱️ Ollama Timeout - dauert zu lange")
            return "⏱️ Die LLM-Anfrage dauert zu lange. Bitte versuchen Sie es später erneut."
        except requests.exceptions.ConnectionError:
            print("🔌 Ollama Verbindungsfehler")
            return "🔌 Ollama ist nicht erreichbar. Stellen Sie sicher, dass 'ollama serve' läuft."
        except Exception as e:
            print(f"❌ Ollama Fehler: {e}")
            return f"❌ Fehler bei der LLM-Generierung: {e}"
    '''
    def _clean_llm_output(self, text: str) -> str:
        """
        Minimales Post-Processing der LLM-Ausgabe.
        Entfernt nur offensichtliche Probleme, ohne die LLM-Kreativität einzuschränken.
        """
        if not text:
            return text

        # Entferne alle Zeilen, die mit typischen Einleitungen beginnen

        lines = text.split('\n')
        cleaned_lines = []

        for line in lines:
            line = line.strip()
            # Entferne leere Zeilen und Einleitungen
            if not line:
                continue
            if re.match(r'^(Einleitung|Abschluss|Hier|Für Ihre|Zusammenfassung)[:\s]', line, re.IGNORECASE):
                continue
            # Entferne Zeilen mit "Wohnung:" (wir wollen "Wohnung 1:" Format)
            if line.startswith('Wohnung:') and not re.match(r'Wohnung \d+:', line):
                continue
            cleaned_lines.append(line)

        # Stelle sicher, dass Wohnungen korrekt nummeriert sind
        text = '\n'.join(cleaned_lines)
        text = re.sub(r'Wohnung (\d+):', r'\nWohnung \1:', text)

        # Entferne mehrfache Leerzeichen
        text = ' '.join(text.split())

        # Korrigiere häufige Fehler
        replacements = {
            "Wohngemeinschaft": "Wohnung",
            "Wohngemeinschaften": "Wohnungen",
            "dreistimmige": "3-Zimmer",
            "zweistimmige": "2-Zimmer",
            "vierstimmige": "4-Zimmer",
            "fünfstimmige": "5-Zimmer",
            "Sbahn": "S-Bahn",
            "Ubahn": "U-Bahn",
            "hohes Maß an Konvenienz": "gute Ausstattung",
            "in der Nähe von": "nah an",
            "für Ihre Bedürfnisse": "",
            "von Vorteil sein könnte": "",
            "ermöglicht": "bietet",
            "unterstützt": "bietet",
        }

        for wrong, correct in replacements.items():
            text = text.replace(wrong, correct)

        return text
    '''

    def format_detailed(self, results: List[Dict[str, Any]], query: str = "") -> str:
        """
        Detailed formatter that matches the output style of test_retriever.py.
        Includes all apartment parameters and features in a clean, readable format.

        Args:
            results: Ranked apartment results
            query: Original query (for context)

        Returns:
            str: Formatted apartment listings with all details
        """
        if not results:
            return self._format_no_results(query)

        # Header with query info
        output = f"\n{'=' * 80}\n"

        if query:
            output += f"SUCHERGEBNISSE FÜR: \"{query}\"\n"
        else:
            output += "SUCHERGEBNISSE\n"
        output += f"{'=' * 80}\n"

        target_features = self.last_target_features if hasattr(
            self, 'last_target_features') else []

        if target_features:
            output += f"🎯 GESUCHTE MERKMALE: {', '.join(target_features)}\n"

            # Zähle wie viele Wohnungen die gewünschten Features haben
            feature_counts = {f: 0 for f in target_features}
            for apt in results:
                apt_features = apt.get('district_features', [])
                for f in target_features:
                    if f in apt_features:
                        feature_counts[f] += 1

            output += "📊 MERKMALE IN ERGEBNISSEN:\n"
            for f, count in feature_counts.items():
                percentage = (count / len(results)) * 100
                output += f"   • {f}: {count}/{len(results)} Wohnungen ({percentage:.0f}%)\n"
            output += "\n"

        output += f"📊 GEFUNDENE WOHNUNGEN: {len(results)}\n\n"

        # List each apartment with full details
        for i, apt in enumerate(results, 1):
            output += self._format_single_apartment(apt, i, target_features)

        # Footer with summary
        output += f"\n{'─' * 80}\n"
        output += f"🏁 Ende der Suchergebnisse - {len(results)} Wohnungen gefunden\n"

        return output

    def _format_single_apartment(self, apt: Dict[str, Any], index: int, target_features: Optional[List[str]] = None) -> str:
        """
        Format a single apartment with all details, matching test_retriever.py style.
        """
        output = f"[{index}] Apartment ID: {apt.get('apartment_id', 'N/A')}\n"
        output += f"    Score: {apt.get('score', 0):.4f}\n"

        # Price, Rooms, Size (one line)
        price = apt.get('price', 'N/A')
        rooms = apt.get('rooms', 'N/A')
        size = apt.get('size', 'N/A')
        output += f"    💰 Price: {price} EUR | 🛏️  Rooms: {rooms} | 📐 Size: {size} sqm\n"

        # Location
        address = apt.get('address', 'N/A')
        district = apt.get('district', 'N/A')
        neighborhood = apt.get('neighborhood', 'N/A')
        output += f"    📍Adress: {address} | District: {district} | Neighborhood: {neighborhood}\n"

        # Additional details (floor, type, first tenant)
        floor = apt.get('floor', 'N/A')
        apt_type = apt.get('apt_type', 'N/A')
        first_tenant = apt.get('first_tenant', 'N/A')
        output += f"    🚪 Floor: {floor} | 🏢 Type: {apt_type} | 🔑 First tenant: {first_tenant}\n"

        # District features
        features = apt.get('district_features', [])

        if target_features:
            matched = [f for f in target_features if f in features]
            opposite = []
            for f in target_features:
                if f.startswith('high ') and f"low {f[5:]}" in features:
                    opposite.append(f"✗ {f}")
                elif f.startswith('low ') and f"high {f[4:]}" in features:
                    opposite.append(f"✗ {f} (hoch statt niedrig)")

            if matched:
                output += f"    ✅ GEWÜNSCHTE MERKMALE GEFUNDEN: {', '.join(matched)}\n"
            if opposite:
                output += f"    ⚠️ GEGENTEILIGE MERKMALE: {', '.join(opposite)}\n"

        if features:
            output += f"    ✨ Features ({len(features)}):\n"
            # Show first 15 features (like test_retriever.py)
            for feat in features[:15]:
                if target_features and feat in target_features:
                    output += f"       • ✅ **{feat}**\n"
                else:
                    output += f"       • {feat}\n"
            if len(features) > 15:
                output += f"       • ... und {len(features) - 15} weitere\n"
        else:
            output += f"    ✨ Features: Keine besonderen Merkmale\n"

        # Text preview
        text = apt.get('text', '')
        if text:
            output += f"    📝 Text: {text[:450]}...\n"

        output += "\n"
        return output

    def _format_no_results(self, query: str = "") -> str:
        """
        Format a user-friendly message when no results are found.
        """
        output = f"\n{'=' * 80}\n"
        if query:
            output += f"SUCHERGEBNISSE FÜR: \"{query}\"\n"
        else:
            output += "SUCHERGEBNISSE\n"
        output += f"{'=' * 80}\n"
        output += "\n❌ Keine Wohnungen gefunden, die Ihren Suchkriterien entsprechen.\n\n"

        if query:
            output += "Mögliche Gründe:\n"
            output += "• Die Filterkombination ist zu streng (z.B. 5-Zimmer Penthouse unter 1000€)\n"
            output += "• Es gibt keine Wohnungen in der Datenbank, die Ihren Kriterien entsprechen\n"
            output += "• Versuchen Sie die Filter zu lockern (höherer Preis, andere Zimmeranzahl)\n"

        output += f"\n{'=' * 80}\n"
        return output

    def format_simple(self, results: List[Dict[str, Any]], max_results: int = 10) -> str:
        """
        Simple fallback formatter without LLM (compact version).
        Useful for quick debugging or when LLM is unavailable.
        """
        if not results:
            return "❌ Keine Wohnungen gefunden."

        output = f"🏠 GEFUNDENE WOHNUNGEN ({len(results[:max_results])}):\n\n"

        for i, apt in enumerate(results[:max_results], 1):
            features = apt.get('district_features', [])
            features_str = ', '.join(features[:3]) if features else '-'

            output += f"{i}. **{apt.get('apt_type', 'Wohnung')}** "
            output += f" {apt.get('address', apt.get('address'))} \n"
            output += f"in {apt.get('neighborhood', apt.get('district', 'Berlin'))}\n"
            output += f"   💰 {apt.get('price', 'N/A')} EUR | 🛏️ {apt.get('rooms', 'N/A')} Zi. | 📐 {apt.get('size', 'N/A')} qm\n"
            output += f"   📍 {apt.get('district', 'N/A')} | {apt.get('neighborhood', 'N/A')}\n"
            output += f"   ✨ Features: {features_str}\n"
            output += f"   📊 Relevanz: {apt.get('score', 0):.3f}\n\n"

        return output

    # Example usage (for testing)
if __name__ == "__main__":
    # This is just for demonstration - in production, results would come from ApartmentRetriever
    sample_results = [
        {
            "apartment_id": "609a3b272e7d5a5fc22073d7d1ed97345fa6ee6e71faea2196dde9af097a0968",
            "score": 0.7565,
            "price": 643.0,
            "rooms": 2.0,
            "size": 58.0,
            "floor": "2",
            "apt_type": "Studio",
            "first_tenant": "no",
            "district": "Reinickendorf",
            "neighborhood": "Märkisches Viertel",
            "district_features": ["low sport coverage", "high bike infrastructure", "sbahn hub", "public transport hub"],
            "text": "2.0-room Studio, priced at 643.0 EUR per month, with a living area of 58.0 square meters. Located at , 13439 Viertel Berlin..."
        }
    ]

    generator = ResponseGenerator()
    response = generator.format_detailed(
        sample_results, "Studio with good public transport under 1200")
    print(response)
