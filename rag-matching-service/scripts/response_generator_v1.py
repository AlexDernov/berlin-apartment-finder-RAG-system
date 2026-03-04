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
        include_llm: bool = True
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

        # Take top results (already ranked by score from retriever)
        top_results = results[:max_results]

        if include_llm:
            try:
                # Prüfe ob Ollama verfügbar ist
                if not self._is_ollama_available():
                    print("⚠️ Ollama nicht verfügbar, verwende Fallback-Formatter")
                    return self.format_detailed(top_results, query)

                # LLM versuchen
                prompt = self._build_llm_prompt(query, top_results)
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
    '''

    def _build_llm_prompt(self, query: str, results: List[Dict[str, Any]]) -> str:
        """
        Build a concise, structured prompt for the LLM.
        Strict output format enforced to avoid rambling or hallucination.
        """
        # Build apartment data block
        apartments_block = ""
        prices = [apt.get('price') for apt in results if apt.get('price')]
        avg_price = round(sum(prices) / len(prices), 0) if prices else 0

        for i, apt in enumerate(results, 1):
            features = apt.get('district_features', [])
            # Pick only the most relevant features (max 5)
            top_features = features[:5] if features else []
            features_str = ", ".join(
                top_features) if top_features else "keine besonderen Merkmale"

            floor = apt.get('floor', 'N/A')
            floor_display = floor if floor not in [
                'unknown', None, ''] else 'N/A'

            apartments_block += f"""
    **Wohnung {i}**
    - Preis: {apt.get('price', 'N/A')} EUR/Monat
    - Zimmer: {apt.get('rooms', 'N/A')} | Größe: {apt.get('size', 'N/A')} m²
    - Bezirk: {apt.get('district', 'N/A')} | Kiez: {apt.get('neighborhood', 'N/A')}
    - Etage: {floor_display} | Typ: {apt.get('apt_type', 'N/A')} | Erstbezug: {apt.get('first_tenant', 'N/A')}
    - Top-Merkmale: {features_str}
    - Relevanz-Score: {apt.get('score', 0):.3f}
    """

            prompt = f"""Du bist ein professioneller Berliner Wohnungsvermittler. Antworte auf Deutsch, präzise und strukturiert.

    SUCHANFRAGE DES NUTZERS: "{query}"

    GEFUNDENE WOHNUNGEN:
    {apartments_block}

    ANWEISUNGSFORMAT – halte dich STRIKT daran:

    Schreibe eine professionelle Zusammenfassung nach diesem Muster:

    ---
    **Suchergebnisse – {len(results)} Wohnungen gefunden**
    Durchschnittspreis: {avg_price} EUR/Monat

    [Für jede Wohnung, nummeriert von 1 bis {len(results)}:]

    **Wohnung [N] – [Kiez], [Bezirk]**
    💰 [Preis] EUR | 🛏️ [Zimmer] Zi. | 📐 [Größe] m²
    🚪 [Etage] | 🏢 [Typ] | 🔑 Erstbezug: [Ja/Nein]
    ✨ [2–3 relevante Merkmale als kurze Stichpunkte]
    📝 [Maximal 2 Sätze: Warum passt diese Wohnung zur Suchanfrage?]

    [Nach allen Wohnungen:]
    💡 **Tipp:** [Ein kurzer, hilfreicher Satz – nur wenn sinnvoll]
    ---

    REGELN:
    - Keine Einleitung wie "Liebe(r)" oder "Es freut mich"
    - Keine langen Absätze – nur kompakte, strukturierte Infos
    - Keine erfundenen Details – nur was in den Daten steht
    - Kein Fließtext für Wohnungsdetails – nutze die Emoji-Zeilen
    - Antworte NUR im oben gezeigten Format
    """

    def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API with prompt."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.2,        # Lower = more deterministic, less hallucination
                "num_predict": 1200,       # Enough for 5 apartments, not too long
                "top_p": 0.85,             # Nucleus sampling – focused output
                "repeat_penalty": 1.15,    # Reduces repetition
                # Hard stops for unwanted patterns
                "stop": ["---\n\n", "Liebe(r)", "Einleitung"]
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
                cleaned_response = self._clean_llm_output(raw_response)
                return cleaned_response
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

    def _clean_llm_output(self, text: str) -> str:
        """
        Clean and normalize LLM output.
        Removes greeting patterns, excessive whitespace, and formatting artifacts.
        """
        if not text:
            return text

        # Remove common hallucinated greeting patterns
        greeting_patterns = [
            r'^Liebe\(r\)[^,\n]*[,\n]',
            r'^Guten\s+(Tag|Morgen|Abend)[^,\n]*[,\n]',
            r'^Es\s+freut\s+mich[^\n]*\n',
            r'^Herzlich[^\n]*\n',
            r'^Hallo[^,\n]*[,\n]',
            r'^Sehr geehrte[^\n]*\n',
        ]
        for pattern in greeting_patterns:
            text = re.sub(pattern, '', text,
                          flags=re.IGNORECASE | re.MULTILINE)

        # Remove closing sign-off patterns
        signoff_patterns = [
            r'\nBeste\s+Grüße[^\n]*$',
            r'\nMit\s+freundlichen\s+Grüßen[^\n]*$',
            r'\nIhr\s+vertrauensvoller[^\n]*$',
            r'\nIch\s+stehe\s+Ihnen\s+jederzeit[^\n]*$',
            r'\nBei\s+Fragen\s+stehe\s+ich[^\n]*$',
        ]
        for pattern in signoff_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)

        # Collapse 3+ newlines to 2
        text = re.sub(r'\n{3,}', '\n\n', text)

        # Fix common typos / formatting errors
        replacements = {
            "Sbahn": "S-Bahn",
            "Ubahn": "U-Bahn",
            "Wohngemeinschaft": "Wohnung",
        }
        for wrong, correct in replacements.items():
            text = text.replace(wrong, correct)

        return text.strip()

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
        output += f"📊 GEFUNDENE WOHNUNGEN: {len(results)}\n\n"

        # List each apartment with full details
        for i, apt in enumerate(results, 1):
            output += self._format_single_apartment(apt, i)

        # Footer with summary
        output += f"\n{'─' * 80}\n"
        output += f"🏁 Ende der Suchergebnisse - {len(results)} Wohnungen gefunden\n"

        return output

    def _format_single_apartment(self, apt: Dict[str, Any], index: int) -> str:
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
        district = apt.get('district', 'N/A')
        neighborhood = apt.get('neighborhood', 'N/A')
        output += f"    📍 District: {district} | Neighborhood: {neighborhood}\n"

        # Additional details (floor, type, first tenant)
        floor = apt.get('floor', 'N/A')
        apt_type = apt.get('apt_type', 'N/A')
        first_tenant = apt.get('first_tenant', 'N/A')
        output += f"    🚪 Floor: {floor} | 🏢 Type: {apt_type} | 🔑 First tenant: {first_tenant}\n"

        # District features
        features = apt.get('district_features', [])
        if features:
            output += f"    ✨ Features ({len(features)}):\n"
            # Show first 15 features (like test_retriever.py)
            for feat in features[:15]:
                output += f"       • {feat}\n"
            if len(features) > 15:
                output += f"       • ... und {len(features) - 15} weitere\n"
        else:
            output += f"    ✨ Features: Keine besonderen Merkmale\n"

        # Text preview
        text = apt.get('text', '')
        if text:
            output += f"    📝 Text: {text[:150]}...\n"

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
