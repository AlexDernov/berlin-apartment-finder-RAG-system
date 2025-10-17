import pandas as pd
import re
from difflib import get_close_matches

# currency (accepts €, euro, euros, eur; supports thousand separators; includes “below”)
EURO_RX = re.compile(
    r'(?:(?:unter|<=|<|≤|max\.?|bis|under|less than|below|up to)\s*)?'
    r'(\d{1,3}(?:[.,]\d{3})*|\d+)\s*(?:€|euros?|eur)\b',
    re.I
)

# rooms (also accept bedroom/bedrooms/br)
ROOMS_RX = re.compile(
    r'\b(\d{1,2})\s*(?:[- ]?(?:zimmer|rooms?|rm|bed(?:room)?s?))\b',
    re.I
)

# size (add sqm / sq m / square meters)
SURF_RX = re.compile(
    r'\b(\d{1,4})\s*(?:m2|m²|qm|sqm|sq\.?\s*m|square\s*meters?)\b',
    re.I
)


CURRENCY_RX = re.compile(r'(?:unter|<=|<|≤|max\.?|bis|under|less than)?\s*(\d{2,5})\s*(?:€|euros?|eur)', re.I)
TIME_RX     = re.compile(r'(\d{1,2})\s*(-|\s*)?(?:min|minute|minuten)\b', re.I)
MODE_RX     = re.compile(r'\b(bike|fahrrad|rad|walk|zu fu[ßss]|transit|u-bahn|s-bahn|bus)\b', re.I)
LINE_RX     = re.compile(r'\b(U\d|S\d{1,2})\b', re.I)

def _norm(s: str) -> str:
    if not isinstance(s, str): return ""
    s = s.lower()
    s = s.replace("ä","ae").replace("ö","oe").replace("ü","ue").replace("ß","ss")
    return re.sub(r"\s+"," ", re.sub(r"[^a-z0-9\s\-]", " ", s)).strip()

def load_canonical(path: str):
    df = pd.read_csv(path, dtype=str).fillna("")
    idx = []
    for _, r in df.iterrows():
        keys = {_norm(r["district"])}
        if r.get("synonyms"): keys |= {_norm(x) for x in r["synonyms"].split("|")}
        for k in keys:
            idx.append({"key": k, "district": r["district"], "district_id": r["district_id"]})
    return df, pd.DataFrame(idx).drop_duplicates()

# def match_district(text: str, canon_index: pd.DataFrame, cutoff=0.84):
#     t = _norm(text)
#     # substring preference = longest key
#     keys = canon_index["key"].tolist()
#     subs = [(k,len(k)) for k in keys if k and k in t]
#     if subs:
#         k = sorted(subs, key=lambda x: x[1], reverse=True)[0][0]
#         row = canon_index[canon_index["key"]==k].iloc[0]
#         return {"district_id": row["district_id"], "district": row["district"], "method":"substring"}
#     # fuzzy 3-gram
#     grams = set(" ".join(t.split()[i:j]) for i in range(len(t.split())) for j in range(i+1, min(i+4,len(t.split()))+1))
#     uniq = list(set(keys))
#     best = None
#     for g in grams:
#         m = get_close_matches(g, uniq, n=1, cutoff=cutoff)
#         if m:
#             row = canon_index[canon_index["key"]==m[0]].iloc[0]
#             best = {"district_id": row["district_id"], "district": row["district"], "method":"fuzzy"}
#             break
#     return best

def match_district(text: str, canon_index: pd.DataFrame, fuzzy_cutoff: float = 0.84):
    if not isinstance(text, str) or not text.strip():
        return None
    tnorm = _norm(text)

    # 1) substring (prefer longest key)
    keys = canon_index["key"].tolist()
    contained = [(k, len(k)) for k in keys if k and k in tnorm]
    if contained:
        best_key = sorted(contained, key=lambda x: x[1], reverse=True)[0][0]
        row = canon_index[canon_index["key"] == best_key].iloc[0]
        return {"district_id": row["district_id"], "district": row["district"], "method": "substring"}

    # 2) fuzzy over n-grams (RapidFuzz preferred)
    grams = list(_ngram_tokens(text, n=3))
    uniq_keys = list(set(keys))

    if _USE_RAPIDFUZZ:
        # RapidFuzz scores are 0–100; map cutoff 0.84 → 84
        cutoff = int(round(fuzzy_cutoff * 100))
        best = None
        best_score = -1
        for g in grams:
            match = rf_process.extractOne(g, uniq_keys, scorer=rf_fuzz.WRatio, score_cutoff=cutoff)
            if match:
                m_key, score, _ = match  # (match, score, index)
                if score > best_score:
                    best_score = score
                    best = m_key
        if best:
            row = canon_index[canon_index["key"] == best].iloc[0]
            return {"district_id": row["district_id"], "district": row["district"], "method": "fuzzy"}
    else:
        # difflib fallback
        for g in grams:
            matches = get_close_matches(g, uniq_keys, n=1, cutoff=fuzzy_cutoff)
            if matches:
                m = matches[0]
                row = canon_index[canon_index["key"] == m].iloc[0]
                return {"district_id": row["district_id"], "district": row["district"], "method": "fuzzy"}

    return None


def parse_text(text: str, canon_index: pd.DataFrame):
    out = {"budget_eur": None, "travel_time_min": None, "mode": None,
           "lines": [], "district_id": None, "district": None}
    if not isinstance(text, str) or not text.strip(): return out

    m = CURRENCY_RX.search(text); out["budget_eur"] = int(m.group(1)) if m else None
    m = TIME_RX.search(text);     out["travel_time_min"] = int(m.group(1)) if m else None

    # m = EURO_RX.search(text)
    # if m:
    #     num = m.group(1).replace(".", "").replace(",", "")
    #     out["filters"]["price_euro_max"] = int(num)


    mm = MODE_RX.search(text)
    if mm:
        t = mm.group(1).lower()
        out["mode"] = "bike" if t in ("bike","fahrrad","rad") else ("walk" if t.startswith("zu fu") or t=="walk" else "transit")

    out["lines"] = [x.upper() for x in set(LINE_RX.findall(text))]
    md = match_district(text, canon_index)
    if md:
        out["district_id"], out["district"] = md["district_id"], md["district"]
    return out
