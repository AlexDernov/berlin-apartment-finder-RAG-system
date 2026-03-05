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
            'price': 0.20,      # Preis (höher gewichtet)
            'rooms': 0.13,       # Zimmer
            'size': 0.10,        # Größe
            'feature_match': 0.30,  # NEU: Feature-Match (30% Gewichtung!)
            'first_tenant': 0.04,  # Erstbezug
            'floor': 0.05,        # Etage
            'apt_type': 0.05,     # Wohnungstyp
            'district': 0.04,     # Bezirk
            'neighborhood': 0.04,  # Kiez
            'geo': 0.05,                # Geografische Lage
        }
        self.target_features = []
        # Tolerance configuration for soft matching - MUSS mit query_builder übereinstimmen!
        self.room_tolerance = 0.5
        # Asymmetrische Preis-Toleranz:

        # self.price_down_tolerance = 200.0  # 200€ weniger (großzügig)
        self.price_up_tolerance = 50.0     # Nur 50€ mehr (streng)
        self.size_tolerance = 5.0

        self.expected_values = {}

    def set_target_features(self, target_features: List[str]):
        """Setzt die gewünschten Features für den Feature-Match."""
        self.target_features = target_features

    def set_expected_values(self, filters: Dict[str, Any]):
        """Setzt die erwarteten Werte aus den Query-Filtern."""
        self.expected_values = {}

        print(f"\n  📊 Lokaler Ranker - Erwartete Werte mit Toleranzen:")

        # =================================================================
        # 1. PREIS-Filter
        # =================================================================
        if 'price__lte' in filters:
            target_price = filters['price__lte']
            self.expected_values['target_price'] = target_price
            self.expected_values['price_min'] = max(0, target_price * 0.5)
            self.expected_values['price_max'] = target_price + \
                self.price_up_tolerance
            print(f"    Zielpreis: {target_price}€")
            print(f"    Toleranz: -50% / +{self.price_up_tolerance:.0f}€ → "
                  f"[{self.expected_values['price_min']:.0f}€, {self.expected_values['price_max']:.0f}€]")

        # =================================================================
        # 2. ZIMMER-Filter
        # =================================================================
        if 'rooms' in filters:
            rooms = filters['rooms']
            self.expected_values['rooms'] = rooms
            self.expected_values['rooms_min'] = rooms - self.room_tolerance
            self.expected_values['rooms_max'] = rooms + self.room_tolerance
            print(f"    Expected Rooms: {rooms} ±{self.room_tolerance}")

        # =================================================================
        # 3. GRÖßEN-Filter
        # =================================================================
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

        # =================================================================
        # 4. LAGE-Filter
        # =================================================================
        if 'neighborhood' in filters:
            self.expected_values['neighborhood'] = filters['neighborhood']
            print(f"    ✅ Neighborhood: {filters['neighborhood']}")

        if 'district' in filters:
            self.expected_values['district'] = filters['district']
            print(f"    ✅ District: {filters['district']}")

        if 'district_id' in filters:
            self.expected_values['district_id'] = filters['district_id']
            print(f"    ✅ District ID: {filters['district_id']}")

        # =================================================================
        # 5. WOHNUNGSTYP-Filter
        # =================================================================
        if 'apt_type' in filters:
            self.expected_values['apt_type'] = filters['apt_type']
            print(f"    ✅ Apartment Type: {filters['apt_type']}")

        # =================================================================
        # 6. ETAGEN-Filter
        # =================================================================
        if "floor_min" in filters:
            self.expected_values['floor_min'] = filters['floor_min']
            print(f"    ✅ Floor minimum: ≥ {filters['floor_min']}")

        if "floor_max" in filters:
            self.expected_values['floor_max'] = filters['floor_max']
            print(f"    ✅ Floor maximum: ≤ {filters['floor_max']}")

        if "floor_exact" in filters:
            self.expected_values['floor_exact'] = filters['floor_exact']
            self.expected_values['floor_exact_min'] = filters['floor_exact'] - 1
            self.expected_values['floor_exact_max'] = filters['floor_exact'] + 1
            print(f"    ✅ Floor exact: {filters['floor_exact']} ±1")

        if "floor" in filters:
            self.expected_values['floor_special'] = filters['floor']
            print(f"    ✅ Floor special: {filters['floor']}")

        # =================================================================
        # 7. ERSTBEZUG-Filter
        # =================================================================
        if 'first_tenant' in filters:
            self.expected_values['first_tenant'] = filters['first_tenant']
            print(f"    ✅ First Tenant: {filters['first_tenant']}")

        # =================================================================
        # 8. GEO-Filter
        # =================================================================
        if 'geo_distance' in filters:
            self.expected_values['geo_distance'] = filters['geo_distance']
            geo = filters['geo_distance'].get('location', {})
            dist = filters['geo_distance'].get('distance', '3km')
            print(f"    ✅ Geo: near {geo} within {dist}")

    def calculate_price_score(self, price: float) -> tuple:
        """
        Berechnet den Preis-Score mit asymmetrischer Toleranz:
        - Nach unten: 50% des Zielpreises (großzügig)
        - Nach oben: 50€ (streng)

        Die Score-Berechnung verwendet relative Abweichungen für günstigere Preise
        und absolute Abweichungen für teurere Preise.

        Returns:
            tuple: (score, info_string)
        """
        target = self.expected_values['target_price']

        # Relative Toleranz nach unten (50% vom Zielpreis)
        min_allowed = target * 0.5

        # Absolute Toleranz nach oben (50€)
        max_allowed = target + 50.0

        # Prüfen ob Preis außerhalb der Toleranz
        if price < min_allowed:
            return 0.3, f"zu günstig ({price:.0f}€ < {min_allowed:.0f}€)"

        if price > max_allowed:
            return 0.3, f"zu teuer ({price - max_allowed:.0f}€ über +50€)"

        # Innerhalb der Toleranz: Je näher am Ziel, desto besser
        if price <= target:
            # Unter dem Zielpreis (günstiger) - relative Abweichung
            # Berechne wie viel Prozent günstiger
            # z.B. 0.2 für 20% günstiger
            discount_percent = (target - price) / target

            if discount_percent <= 0.1:  # Bis 10% günstiger
                score = 1.3 - (discount_percent / 0.1) * 0.1  # 1.30 bis 1.20
                info = f"{discount_percent:.1%} günstiger"
            elif discount_percent <= 0.2:  # 10-20% günstiger
                score = 1.2 - ((discount_percent - 0.1) /
                               0.1) * 0.2  # 1.20 bis 1.00
                info = f"{discount_percent:.1%} günstiger"
            elif discount_percent <= 0.3:  # 20-30% günstiger
                score = 1.0 - ((discount_percent - 0.2) /
                               0.1) * 0.2  # 1.00 bis 0.80
                info = f"{discount_percent:.1%} günstiger"
            else:  # 30-50% günstiger
                score = 0.8 - ((discount_percent - 0.3) /
                               0.2) * 0.2  # 0.80 bis 0.60
                info = f"{discount_percent:.1%} günstiger"
        else:
            # Über dem Zielpreis (teurer) - absolute Abweichung (strenger)
            overshoot = price - target  # absolute Euro-Abweichung

            if overshoot <= 10:
                score = 1.2 - (overshoot / 10) * 0.2  # 1.20 bis 1.00
                info = f"{overshoot:.0f}€ teurer"
            elif overshoot <= 25:
                score = 1.0 - ((overshoot - 10) / 15) * 0.3  # 1.00 bis 0.70
                info = f"{overshoot:.0f}€ teurer"
            else:  # 25-50€
                score = 0.7 - ((overshoot - 25) / 25) * 0.2  # 0.70 bis 0.50
                info = f"{overshoot:.0f}€ teurer"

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
        # NEU: FEATURE-MATCH SCORE (nach Preis, vor Zimmer)
        # =================================================================
        if self.target_features:
            apartment_features = apartment.get('district_features', [])
            feature_score, match_count, opposite_count = self._calculate_feature_match_score(
                apartment_features, self.target_features
            )
            total_score += feature_score * self.weights['feature_match']
            total_weight += self.weights['feature_match']

            if match_count > 0 or opposite_count > 0:
                info = f"{match_count}/{len(self.target_features)} Treffer"
                if opposite_count > 0:
                    info += f", {opposite_count} Gegenteile"
                print(f"    ✨ Feature Match: {feature_score:.3f} ({info})")

        # =================================================================
        # 1. PREIS-SCORE (mit relativer Toleranz)
        # =================================================================
        price = apartment.get('price')
        if price and price > 0 and 'target_price' in self.expected_values:
            target = self.expected_values['target_price']
            price_min = self.expected_values.get('price_min', target * 0.5)
            price_max = self.expected_values.get('price_max', target + 50)

            if price_min <= price <= price_max:
                # Je näher am Ziel, desto besser
                if price <= target:
                    discount = (target - price) / target
                    price_score = 1.0 + discount
                    price_score = min(1.5, price_score)
                    info = f"{discount:.1%} günstiger"
                else:
                    premium = (price - target) / target
                    price_score = 1.0 - premium
                    price_score = max(0.7, price_score)
                    info = f"{premium:.1%} teurer"
            else:
                price_score = 0.3
                info = "außerhalb Toleranz"

            total_score += price_score * self.weights['price']
            total_weight += self.weights['price']
            print(f"    💰 Preis {price}€: Score {price_score:.3f} ({info})")
            pass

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
                rooms_score = 0.0
                info = "außerhalb Toleranz"

            total_score += rooms_score * self.weights['rooms']
            total_weight += self.weights['rooms']
            print(
                f"    🛏️  Zimmer {rooms} (erwartet {expected}): Score {rooms_score:.3f} ({info})")

        # =================================================================
        # 3. GRÖßEN-SCORE
        # =================================================================
        size = apartment.get('size')
        if size and size > 0:
            size_score = 1.0
            size_info = []

            if 'min_size' in self.expected_values:
                min_size = self.expected_values['min_size']
                min_tolerance = self.expected_values.get(
                    'min_size_tolerance', min_size - 5)

                if size < min_tolerance:
                    size_score = 0.0  # Streng: unter Toleranz = 0
                    size_info.append(
                        f"unter Toleranz (<{min_tolerance:.0f}qm)")
                elif size < min_size:
                    size_score = 0.7
                    size_info.append(
                        f"etwas klein ({size-min_size:.0f}qm zu wenig)")
                else:
                    bonus = min(0.2, (size - min_size) / min_size * 0.2)
                    size_score += bonus
                    size_info.append(f"{bonus:.0%} Bonus")

            if 'max_size' in self.expected_values:
                max_size = self.expected_values['max_size']
                max_tolerance = self.expected_values.get(
                    'max_size_tolerance', max_size + 5)

                if size > max_tolerance:
                    size_score = 0.0  # Streng: über Toleranz = 0
                    size_info.append(f"über Toleranz (>{max_tolerance:.0f}qm)")
                elif size > max_size:
                    size_score = 0.7
                    size_info.append(
                        f"etwas groß ({size-max_size:.0f}qm zu viel)")

            total_score += size_score * self.weights['size']
            total_weight += self.weights['size']
            info = f" ({', '.join(size_info)})" if size_info else ""
            print(f"    📐 Größe {size}qm: Score {size_score:.3f}{info}")

        # =================================================================
        # 4. APARTMENT-TYP SCORE
        # =================================================================
        apt_type = apartment.get('apt_type')
        if apt_type and 'apt_type' in self.expected_values:
            expected = self.expected_values['apt_type']
            type_score = 1.0 if apt_type == expected else 0.0
            info = "Match" if apt_type == expected else "kein Match"
            total_score += type_score * self.weights['apt_type']
            total_weight += self.weights['apt_type']
            print(
                f"    🏠 Typ {apt_type} (erwartet {expected}): Score {type_score:.3f} ({info})")

        # =================================================================
        # NEU: NEIGHBORHOOD SCORE
        # =================================================================
        neighborhood = apartment.get('neighborhood')
        if neighborhood and 'neighborhood' in self.expected_values:
            expected = self.expected_values['neighborhood']
            if neighborhood == expected:
                neighborhood_score = 1.0
                info = "Match"
            else:
                neighborhood_score = 0.0  # STRENG! Keine Punkte für falschen Stadtteil
                info = f"falscher Stadtteil: {neighborhood}"

            total_score += neighborhood_score * \
                self.weights.get('neighborhood', 0.1)
            total_weight += self.weights.get('neighborhood', 0.1)
            print(
                f"    🏘️ Kiez {neighborhood} (erwartet {expected}): Score {neighborhood_score:.3f} ({info})")

        # =================================================================
        # 5. DISTRICT-SCORE
        # =================================================================
        district = apartment.get('district')
        if district and 'district' in self.expected_values:
            expected = self.expected_values['district']
            if district == expected:
                district_score = 1.0
                info = "Match"
            else:
                district_score = 0.0  # STRENG
                info = f"falscher Bezirk: {district}"

            total_score += district_score * self.weights['district']
            total_weight += self.weights['district']
            print(
                f"    🗺️ Bezirk {district} (erwartet {expected}): Score {district_score:.3f} ({info})")

        # =================================================================
        # 6. FLOOR-SCORE (mit Toleranzen)
        # =================================================================
        floor = apartment.get('floor')
        if floor:
            floor_score = 1.0
            floor_info = []

            # Check if floor is numeric (convert string to int if possible)
            floor_numeric = None
            if str(floor).isdigit():
                floor_numeric = int(floor)

            # Minimum floor check
            if 'floor_min' in self.expected_values:
                min_floor = self.expected_values['floor_min']
                if floor_numeric and floor_numeric >= min_floor:
                    floor_info.append(f"≥{min_floor}")
                elif floor_numeric:
                    floor_score *= 0.3
                    floor_info.append(f"zu niedrig (<{min_floor})")
                else:
                    floor_score *= 0.5
                    floor_info.append(f"keine Zahl (spezial)")

            # Maximum floor check
            if 'floor_max' in self.expected_values:
                max_floor = self.expected_values['floor_max']
                if floor_numeric and floor_numeric <= max_floor:
                    floor_info.append(f"≤{max_floor}")
                elif floor_numeric:
                    floor_score *= 0.3
                    floor_info.append(f"zu hoch (>{max_floor})")
                else:
                    floor_score *= 0.5
                    floor_info.append(f"keine Zahl (spezial)")

            # Exact floor check (with tolerance ±1)
            if 'floor_exact' in self.expected_values:
                exact = self.expected_values['floor_exact']
                exact_min = self.expected_values['floor_exact_min']
                exact_max = self.expected_values['floor_exact_max']

                if floor_numeric:
                    if exact_min <= floor_numeric <= exact_max:
                        if floor_numeric == exact:
                            floor_info.append(f"exakt {exact}")
                        else:
                            floor_score *= 0.9
                            floor_info.append(f"nahe {exact} (±1)")
                    else:
                        floor_score *= 0.3
                        floor_info.append(f"zu weit von {exact}")
                else:
                    floor_score *= 0.3
                    floor_info.append(f"keine Zahl, erwartet {exact}")

            # Special floor check (EG, top, etc.)
            if 'floor_special' in self.expected_values:
                expected_special = self.expected_values['floor_special']
                if str(floor).lower() == expected_special.lower():
                    floor_info.append(f"exakt {expected_special}")
                elif (expected_special in ['top', 'penthouse', 'dachgeschoss'] and
                      floor in ['top', 'penthouse', 'dachgeschoss', 'DG']):
                    floor_score *= 0.8
                    floor_info.append(f"ähnlich (Top-Lage)")
                elif (expected_special in ['eg', 'erdgeschoss', 'ground'] and
                      floor in ['eg', 'erdgeschoss', 'ground floor', 'EG']):
                    floor_score *= 0.8
                    floor_info.append(f"ähnlich (Erdgeschoss)")
                else:
                    floor_score *= 0.3
                    floor_info.append(f"falsch (erwartet {expected_special})")

            # If no floor filters, use default
            if not floor_info:
                floor_info.append("OK")

            total_score += floor_score * self.weights['floor']
            total_weight += self.weights['floor']
            info = f" ({', '.join(floor_info)})" if floor_info else ""
            print(f"    🚪 Etage {floor}: Score {floor_score:.3f}{info}")

        # =================================================================
        # 8. FIRST-TENANT SCORE
        # =================================================================
        first_tenant = apartment.get('first_tenant')
        if first_tenant and 'first_tenant' in self.expected_values:
            expected = self.expected_values['first_tenant']
            tenant_score = 1.0 if str(first_tenant).lower() == str(
                expected).lower() else 0.0
            info = "Match" if tenant_score == 1.0 else f"kein Erstbezug"

            total_score += tenant_score * self.weights['first_tenant']
            total_weight += self.weights['first_tenant']
            print(
                f"    🔑 Erstbezug {first_tenant} (erwartet {expected}): Score {tenant_score:.3f} ({info})")

        # =================================================================
        # 9. GEO-SCORE (vereinfacht)
        # =================================================================
        if 'geo_distance' in self.expected_values:
            geo = apartment.get('geo')
            if geo and 'lat' in geo and 'lon' in geo:
                geo_config = self.expected_values['geo_distance']
                target = geo_config.get('location', {})
                distance_str = geo_config.get('distance', '3km')
                max_distance = self._parse_distance(distance_str)

                if 'lat' in target and 'lon' in target:
                    # Vereinfachte Distanzberechnung
                    lat_diff = abs(geo['lat'] - target['lat'])
                    lon_diff = abs(geo['lon'] - target['lon'])
                    distance = math.sqrt(lat_diff**2 + lon_diff**2) * 111

                    if distance <= max_distance:
                        geo_score = 1.0 - (distance / max_distance) * 0.3
                        geo_score = max(0.7, geo_score)
                        info = f"{distance:.1f}km (innerhalb)"
                    else:
                        geo_score = 0.0  # STRENG
                        info = f"{distance:.1f}km (außerhalb)"

                    total_score += geo_score * self.weights['geo']
                    total_weight += self.weights['geo']
                    print(
                        f"    📍 Distanz {distance:.1f}km: Score {geo_score:.3f} ({info})")

        # =================================================================
        # Normalisieren
        # =================================================================
        if total_weight > 0:
            final_score = total_score / total_weight
        else:
            final_score = 0.5

        print(f"    📊 LOKALER SCORE: {final_score:.3f}")
        return final_score

    def _calculate_feature_match_score(self, apartment_features: List[str],
                                       target_features: List[str]) -> float:
        """
        Berechnet wie gut die Apartment-Features zu den gewünschten passen.
        """
        if not target_features or not apartment_features:
            return 0.5

        matches = 0
        opposites = 0

        for target in target_features:
            if target in apartment_features:
                matches += 1
            # Prüfe auf gegenteilige Features (z.B. "low public transport hub" vs "high public transport hub")
            elif target.startswith('high ') and f"low {target[5:]}" in apartment_features:
                opposites += 1  # Strafe für gegenteiliges Feature
            elif target.startswith('low ') and f"high {target[4:]}" in apartment_features:
                opposites += 1

        if matches == 0 and opposites == 0:
            return 0.3, 0, 0

        # Basis-Score: 0.5 + (matches / len(target_features)) * 0.5
        base_score = 0.5 + (matches / len(target_features)) * 0.5
        # Strafe abziehen (maximal 0.5)
        final_score = max(0.1, base_score - (opposites * 0.25))

        return min(1.0, final_score), matches, opposites

    def _parse_distance(self, distance_str: str) -> float:
        """
        Parst Entfernungsangaben wie '3km' oder '1.5km' in Kilometer als Float.

        Args:
            distance_str: Entfernungsangabe (z.B. '3km', '1.5km', '500m')

        Returns:
            float: Entfernung in Kilometern
        """
        if not distance_str:
            return 3.0  # Default

        distance_str = distance_str.lower().strip()

        try:
            if distance_str.endswith('km'):
                return float(distance_str[:-2])
            elif distance_str.endswith('m'):
                # Meter in Kilometer umrechnen
                return float(distance_str[:-1]) / 1000
            else:
                # Wenn keine Einheit, nehmen wir Kilometer an
                return float(distance_str)
        except (ValueError, TypeError):
            print(
                f"⚠️ Could not parse distance: '{distance_str}', using default 3km")
            return 3.0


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
        es_scores_available: bool = True,
        target_features: Optional[List[str]] = None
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

        # ── Fix 1: ES-Score Normalisierung ──────────────────────────────────────
        all_es_scores = [h.get("_score", 0.0) for h in hits]
        max_es_score = max(all_es_scores) if all_es_scores else 1.0
        min_es_score = min(all_es_scores) if all_es_scores else 0.0
        score_range = max_es_score - min_es_score if max_es_score != min_es_score else 1.0
        print(f"   📊 ES Score Range: {min_es_score:.3f} – {max_es_score:.3f}")
        # ───

        if self.use_local_ranking and query_filters:
            self.local_ranker.set_expected_values(query_filters)
            if target_features:
                self.local_ranker.set_target_features(target_features)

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
                "address": src.get("address"),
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
            # ── Fix 1: Normalisierter ES-Score (0.0 – 1.0) ──────────────────────
            raw_es = apartment_data["es_score"]
            normalized_es = (raw_es - min_es_score) / score_range
            # ────────────────────────────────────────────────────────────────────
            if self.use_local_ranking and query_filters:
                local_score = self.local_ranker.calculate_local_score(
                    apartment_data)
                apartment_data["local_score"] = local_score

                if es_scores_available and raw_es > 0:
                    has_price_filter = 'price__lte' in query_filters
                    has_rooms_filter = 'rooms' in query_filters

                    if has_price_filter or has_rooms_filter:
                        # Strukturierte Filter → lokaler Score wichtiger
                        combined_score = (normalized_es * 0.3) + \
                            (local_score * 0.7)
                    else:
                        # Nur Feature-Filter → ES-Score wichtiger
                        combined_score = (normalized_es * 0.6) + \
                            (local_score * 0.4)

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
