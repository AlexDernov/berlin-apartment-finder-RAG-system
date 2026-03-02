"""
Result formatting and deduplication for Elasticsearch responses.

Handles the transformation of raw Elasticsearch hits into clean,
structured API responses including:

- Apartment-level deduplication (multiple chunks → one apartment)
- Optional local re-ranking based on structured filters
- Hybrid scoring (Elasticsearch + local score)
"""
from typing import Dict, Any, List, Set, Optional
import numpy as np
import math


class LocalRanker:
    """
    Computes local relevance scores for apartments based on structured query filters.

    The local scoring mechanism complements Elasticsearch scoring by:
    - Applying tolerance-based matching (price, rooms, size)
    - Rewarding proximity to user-defined target values
    - Penalizing deviations outside defined thresholds
    - Combining weighted filter-specific scores into a normalized final score

    This enables fine-grained re-ranking beyond vector similarity.
    """

    def __init__(self):
        # Gewichtung der einzelnen Filter
        self.weights = {
            'price': 0.35,      # Preis (höher gewichtet)
            'rooms': 0.20,       # Zimmer
            'size': 0.15,        # Größe
            'first_tenant': 0.05,  # Erstbezug
            'floor': 0.05,        # Etage
            'apt_type': 0.08,     # Wohnungstyp
            'district': 0.07,     # Bezirk
            'neighborhood': 0.05,  # Kiez
        }

        # Tolerance configuration for soft matching - MUSS mit query_builder übereinstimmen!
        self.room_tolerance = 0.5
        # Asymmetrische Preis-Toleranz:
        self.price_down_tolerance = 200.0  # 200€ weniger (großzügig)
        self.price_up_tolerance = 50.0     # Nur 50€ mehr (streng)
        self.size_tolerance = 5.0

        self.expected_values = {}

    def set_expected_values(self, filters: Dict[str, Any]):
        """Setzt die erwarteten Werte aus den Query-Filtern."""
        self.expected_values = {}

        print(f"\n  📊 Lokaler Ranker - Erwartete Werte mit Toleranzen:")

        # Preis-Filter mit asymmetrischer Toleranz
        if 'price__lte' in filters:
            target_price = filters['price__lte']
            self.expected_values['target_price'] = target_price
            self.expected_values['price_min'] = max(
                0, target_price - self.price_down_tolerance)
            self.expected_values['price_max'] = target_price + \
                self.price_up_tolerance
            print(f"    Zielpreis: {target_price}€")
            print(f"    Toleranz: -{self.price_down_tolerance:.0f}€ / +{self.price_up_tolerance:.0f}€ → "
                  f"[{self.expected_values['price_min']:.0f}€, {self.expected_values['price_max']:.0f}€]")

        # Zimmer-Filter mit Toleranz
        if 'rooms' in filters:
            rooms = filters['rooms']
            self.expected_values['rooms'] = rooms
            self.expected_values['rooms_min'] = rooms - self.room_tolerance
            self.expected_values['rooms_max'] = rooms + self.room_tolerance
            print(f"    Expected Rooms: {rooms} ±{self.room_tolerance}")

        # Größen-Filter mit Toleranz
        if 'size__gte' in filters:
            min_size = filters['size__gte']
            self.expected_values['min_size'] = min_size
            self.expected_values['min_size_tolerance'] = min_size - \
                self.size_tolerance
            print(
                f"    Min Size: {min_size}qm (Toleranz: -{self.size_tolerance}qm → {min_size - self.size_tolerance}qm)")

        if 'size__lte' in filters:
            max_size = filters['size__lte']
            self.expected_values['max_size'] = max_size
            self.expected_values['max_size_tolerance'] = max_size + \
                self.size_tolerance
            print(
                f"    Max Size: {max_size}qm (Toleranz: +{self.size_tolerance}qm → {max_size + self.size_tolerance}qm)")

        # Exakte Filter
        if 'apt_type' in filters:
            self.expected_values['apt_type'] = filters['apt_type']
            print(f"    Expected Apartment Type: {filters['apt_type']}")

    def calculate_price_score(self, price: float) -> tuple:
        """
        Berechnet den Preis-Score mit asymmetrischer Toleranz:
        - Nach unten: 200€ weniger (großzügig)
        - Nach oben: nur 50€ mehr (streng)

        Returns:
            tuple: (score, info_string)
        """
        target = self.expected_values['target_price']

        # Prüfen ob Preis außerhalb der Toleranz
        if price < target - self.price_down_tolerance:
            return 0.3, f"zu günstig ({(target - self.price_down_tolerance) - price:.0f}€ unter Toleranz)"

        if price > target + self.price_up_tolerance:
            return 0.3, f"zu teuer ({price - (target + self.price_up_tolerance):.0f}€ über Toleranz)"

        # Innerhalb der Toleranz: Je näher am Ziel, desto besser
        deviation = abs(price - target)

        # Unterschiedliche Gewichtung für unter/über dem Zielpreis
        if price <= target:
            # Unter dem Zielpreis (günstiger) - großzügiger
            if deviation <= 50:
                score = 1.3 - (deviation / 50) * 0.1  # 1.30 bis 1.20
                info = f"{deviation:.0f}€ günstiger"
            elif deviation <= 100:
                score = 1.2 - ((deviation - 50) / 50) * 0.2  # 1.20 bis 1.00
                info = f"{deviation:.0f}€ günstiger"
            elif deviation <= 150:
                score = 1.0 - ((deviation - 100) / 50) * 0.2  # 1.00 bis 0.80
                info = f"{deviation:.0f}€ günstiger"
            else:  # 150-200€
                score = 0.8 - ((deviation - 150) / 50) * 0.2  # 0.80 bis 0.60
                info = f"{deviation:.0f}€ günstiger"
        else:
            # Über dem Zielpreis (teurer) - strenger
            if deviation <= 20:
                score = 1.2 - (deviation / 20) * 0.2  # 1.20 bis 1.00
                info = f"{deviation:.0f}€ teurer"
            elif deviation <= 35:
                score = 1.0 - ((deviation - 20) / 15) * 0.3  # 1.00 bis 0.70
                info = f"{deviation:.0f}€ teurer"
            else:  # 35-50€
                score = 0.7 - ((deviation - 35) / 15) * 0.2  # 0.70 bis 0.50
                info = f"{deviation:.0f}€ teurer"

        return score, info

    def calculate_local_score(self, apartment: Dict[str, Any]) -> float:
        """
        Berechnet einen lokalen Score für ein Apartment.
        """
        if not self.expected_values:
            return 0.5

        total_score = 0.0
        total_weight = 0.0

        print(f"\n    🔍 Lokale Score-Berechnung:")

        # =================================================================
        # 1. PREIS-SCORE (mit asymmetrischer Toleranz)
        # =================================================================
        price = apartment.get('price')
        if price and price > 0 and 'target_price' in self.expected_values:
            price_score, price_info = self.calculate_price_score(price)

            total_score += price_score * self.weights['price']
            total_weight += self.weights['price']
            print(
                f"    💰 Preis {price}€ (Ziel {self.expected_values['target_price']}€): Score {price_score:.3f} ({price_info})")

        # =================================================================
        # 2. ZIMMER-SCORE (mit Toleranz)
        # =================================================================
        rooms = apartment.get('rooms')
        if rooms and 'rooms' in self.expected_values:
            expected = self.expected_values['rooms']
            rooms_min = expected - self.room_tolerance
            rooms_max = expected + self.room_tolerance

            if rooms_min <= rooms <= rooms_max:
                # Je näher am Ziel, desto besser
                deviation = abs(rooms - expected)
                if deviation <= 0.2:
                    rooms_score = 1.0
                    info = "perfekt"
                elif deviation <= 0.3:
                    rooms_score = 0.95
                    info = "sehr nah"
                else:
                    rooms_score = 0.9
                    info = "innerhalb Toleranz"
            else:
                rooms_score = 0.3
                info = "außerhalb Toleranz"

            total_score += rooms_score * self.weights['rooms']
            total_weight += self.weights['rooms']
            print(
                f"    🛏️  Zimmer {rooms} (erwartet {expected}): Score {rooms_score:.3f} ({info})")

        # =================================================================
        # 3. GRÖßEN-SCORE
        # =================================================================
        size = apartment.get('size')
        if size and size > 0 and 'min_size' in self.expected_values:
            min_size = self.expected_values['min_size']
            if size >= min_size:
                # Bonus für größer
                bonus = min(0.2, (size - min_size) / min_size * 0.2)
                size_score = 1.0 + bonus
                info = f"{bonus:.0%} Bonus"
            else:
                # Penalty für kleiner (mit Toleranz)
                deficit = (min_size - size) / min_size
                if deficit <= 0.1:  # Bis 10% kleiner
                    size_score = 0.9
                    info = "etwas klein"
                else:
                    size_score = 0.6
                    info = "zu klein"

            total_score += size_score * self.weights['size']
            total_weight += self.weights['size']
            print(
                f"    📐 Größe {size}qm (min {min_size}qm): Score {size_score:.3f} ({info})")

        # =================================================================
        # 4. APARTMENT-TYP SCORE
        # =================================================================
        apt_type = apartment.get('apt_type')
        if apt_type and 'apt_type' in self.expected_values:
            expected = self.expected_values['apt_type']
            type_score = 1.0 if apt_type == expected else 0.6
            info = "Match" if apt_type == expected else "kein Match"
            total_score += type_score * self.weights['apt_type']
            total_weight += self.weights['apt_type']
            print(
                f"    🏠 Typ {apt_type} (erwartet {expected}): Score {type_score:.3f} ({info})")

        # =================================================================
        # Normalisieren
        # =================================================================
        if total_weight > 0:
            final_score = total_score / total_weight
        else:
            final_score = 0.5

        print(f"    📊 LOKALER SCORE: {final_score:.3f}")
        return final_score


class ResultFormatter:
    """
    Formats Elasticsearch search results into a clean, de-duplicated list of apartments.
    """

    def __init__(self, use_local_ranking: bool = True):
        self.use_local_ranking = use_local_ranking
        self.local_ranker = LocalRanker()

    def format_results(
        self,
        res: Dict[str, Any],
        k: int,
        query_filters: Optional[Dict[str, Any]] = None,
        es_scores_available: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Convert Elasticsearch hits into a clean, de-duplicated list of apartments.
        """
        hits = res.get("hits", {}).get("hits", [])

        if not hits:
            return []

        results: List[Dict[str, Any]] = []
        seen_apartment_ids: Set[str] = set()

        print(f"\n📊 LOKALES RANKING AKTIV: {self.use_local_ranking}")

        if self.use_local_ranking and query_filters:
            self.local_ranker.set_expected_values(query_filters)

        for hit in hits:
            src = hit.get("_source", {})
            apartment_id = src.get("apartment_id")

            if not apartment_id or apartment_id in seen_apartment_ids:
                continue

            seen_apartment_ids.add(apartment_id)

            # Rohdaten sammeln
            apartment_data = {
                "apartment_id": apartment_id,
                "chunk_id": src.get("chunk_id"),
                "text": src.get("text"),
                "es_score": hit.get("_score", 0.0),
                "price": src.get("price"),
                "rooms": src.get("rooms"),
                "first_tenant": src.get("first_tenant"),
                "floor": src.get("floor"),
                "size": src.get("size"),
                "apt_type": src.get("apt_type"),
                "district": src.get("district"),
                "neighborhood": src.get("neighborhood"),
                "district_features": src.get("district_features", []),
                "geo": src.get("geo"),
            }

            # Lokalen Score berechnen
            if self.use_local_ranking and query_filters:
                local_score = self.local_ranker.calculate_local_score(
                    apartment_data)
                apartment_data["local_score"] = local_score

                # Kombinierter Score (30% ES, 70% lokal)
                if es_scores_available and apartment_data["es_score"] > 0:
                    normalized_es = min(1.0, apartment_data["es_score"] / 2.0)
                    combined_score = (normalized_es * 0.3) + \
                        (local_score * 0.7)
                    apartment_data["score"] = combined_score
                    print(
                        f"    🔄 Hybrid Score: ES={normalized_es:.3f} + lokal={local_score:.3f} = {combined_score:.3f}")
                else:
                    apartment_data["score"] = local_score
                    print(f"    🎯 Nur lokaler Score: {local_score:.3f}")
            else:
                apartment_data["score"] = apartment_data["es_score"]

            results.append(apartment_data)

        # Nach Score sortieren
        results.sort(key=lambda x: x["score"], reverse=True)

        print(f"\n📊 TOP {min(3, len(results))} NACH LOKALEM RANKING:")
        for i, r in enumerate(results[:3]):
            print(
                f"  {i+1}. {r.get('price', 'N/A')}€, {r.get('rooms', 'N/A')} Zi - Score: {r['score']:.3f}")

        return results[:k]
