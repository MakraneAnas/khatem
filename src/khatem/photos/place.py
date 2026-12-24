"""The library's own place records, and the order they give the library for a photo.

The Tiling Database's titles name buildings, cities and regions ("Bou Inania Madrasah, Fez"). For a photo, the
patterns recorded in its building come first, then those of its city, then those of its region. No model decides
this order: labelling never uses Khatem's network.
"""
import re
import unicodedata
from collections import Counter

ALIASES = {"fes": "fez", "marrakech": "marrakesh", "sevilla": "seville", "cordova": "cordoba", "cordoue": "cordoba",
           "tetuan": "tetouan", "granada": "alhambra", "grenade": "alhambra", "caire": "cairo", "damas": "damascus",
           "alep": "aleppo", "ostie": "ostia", "ishmael": "ismail", "ismael": "ismail", "madrasah": "madrasa",
           "medersa": "madrasa", "medrese": "madrasa", "medresa": "madrasa", "maroc": "morocco", "marruecos": "morocco",
           "espana": "spain", "espagne": "spain", "andalus": "spain", "andalusia": "spain", "turkiye": "turkey",
           "turquie": "turkey", "syrie": "syria", "egypte": "egypt", "algerie": "algeria", "tunisie": "tunisia",
           "italia": "italy", "italie": "italy"}
_REGIONS = {"Morocco": "fez meknes marrakesh rabat tetouan casablanca", "Spain": "alhambra seville cordoba toledo",
            "Egypt": "cairo", "Syria": "damascus aleppo", "Turkey": "istanbul konya kayseri edirne sivas bursa",
            "Byzantine, Coptic and medieval Italian": "rome venice ravenna assisi", "Roman floors": "ostia cherchel",
            "Other shores": "tunis tlemcen"}
PLACES = {p: region for region, places in _REGIONS.items() for p in places.split()}
MONUMENTS = {"alhambra"}
COUNTRIES = {"morocco": "Morocco", "spain": "Spain", "egypt": "Egypt", "turkey": "Turkey", "syria": "Syria",
             "italy": "Byzantine, Coptic and medieval Italian", "tunisia": "Other shores", "algeria": "Other shores"}
BUILDING = set("madrasa mosque palace tomb mausoleum zawiya zaouia sala salon patio hall court room gate bab dar han museum "
               "fountain minbar synagogue church basilica alcazar kasbah riad hammam".split())
COMMON = set("of the de del la las los el al du des and in st royal great friday grand old new main small large upper lower "
             "inner outer central "
             # Function words, and parts of buildings, found in the library's titles: alone they name no building
             # ("Fountain from Fez", "A window in the Great Mosque, Damascus", "Tile Museum", "tomb pavement").
             "a an at on from for with by to or after based outside alternative version s north south east west "
             "door doors window windows wall walls floor floors tile tiles panel panels mosaic mosaics pavement "
             "ceiling ceilings courtyard portal porch minaret mihrab prayer winter surround grille grilles brick stone "
             "iron exhibit sculpted national".split())

_DOUBLE = re.compile(r"([^\W\d_])\1+")


def _plain(word: str) -> str:
    return _DOUBLE.sub(r"\1", word)


_ALIAS = {_plain(k): _plain(v) for k, v in ALIASES.items()}
_PLACE = {_plain(k): (k, region) for k, region in PLACES.items()}       # compared form -> (name as written, region)
_MONUMENT = {_plain(w) for w in MONUMENTS}
_MONUMENT_NAME = {_plain(w): w.title() for w in MONUMENTS}
_COUNTRY = {_plain(k): v for k, v in COUNTRIES.items()}
_BUILDING = {_plain(w) for w in BUILDING}
_COMMON = {_plain(w) for w in COMMON}


def _raw(text: str) -> list[str]:
    s = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)).casefold()
    return [_plain(w) for w in re.split(r"[\W_]+", s) if w]


def words(text: str) -> list[str]:
    """Accents removed, lower case, split on anything but letters and digits, doubled letters once, then ALIASES."""
    return [_ALIAS.get(w, w) for w in _raw(text)]


def names(building: str, text: str) -> bool:
    """Whether a catalogue text names this very building: by its own name and its city, or by the kind of building and
    the city when it has no name of its own ("Royal Palace, Fez")."""
    b = set(words(building)) - _COMMON
    own = b - _BUILDING - set(_PLACE) - set(_COUNTRY)
    return (b - _BUILDING if own else b) <= set(words(text))


class Places:
    """The library read once: each pattern's regions, the places its title names, and its building parts."""

    def __init__(self, library: list[dict]):
        self._entries = []
        for e in library:
            parts = [p.strip() for p in (e.get("title") or "").split(",") if p.strip()]
            pw = [words(p) for p in parts]
            places = {w for ws in pw for w in ws if w in _PLACE}
            place_parts = [p for p, ws in zip(parts, pw) if ws and all(w in _PLACE for w in ws)]
            monument = next((p for p, ws in zip(parts, pw)
                             if p in place_parts and any(w in _MONUMENT for w in ws)), None)
            keys = []                                                       # (entry, key words, needs a shared place)
            for p, ws in zip(parts, pw):
                b = {w for w in ws if w in _BUILDING}
                if not b:
                    continue
                key = {w for w in ws if w not in _BUILDING and w not in _COMMON and w not in _PLACE and w not in _COUNTRY}
                name = monument or ", ".join([p] + place_parts)
                if key:
                    keys.append((name, frozenset(key), False))
                elif places:                                                # "Royal Palace, Fez": palace and fez
                    keys.append((name, frozenset(b), True))
            self._entries.append((e["id"], set(e.get("regions") or []), places, keys))
        # How many patterns carry each name: a building's most documented name comes first, so its photos share it
        # whether or not they name its city.
        self._count = Counter(n for *_, keys in self._entries for n in {name for name, _, _ in keys})

    def rank(self, text: str) -> dict:
        t = set(words(text))
        tplaces = {w for w in t if w in _PLACE}
        regions = {_PLACE[w][1] for w in tplaces} | {_COUNTRY[w] for w in t if w in _COUNTRY}
        tiers, alone = {}, set()
        # A photo that names a monument is that monument, whatever room it shows ("Granada" alone is not the Alhambra).
        shared = {_MONUMENT_NAME[w] for w in set(_raw(text)) if w in _MONUMENT_NAME}
        for pid, pregions, places, keys in self._entries:
            names = [name for name, key, strict in keys if key <= t and
                     (bool(places & t) if strict else not places or not tplaces or bool(places & tplaces))]
            if names:
                tiers[pid] = 0
                (shared if places & tplaces else alone).update(names)
            elif places & t:
                tiers[pid] = 1
            elif pregions & regions:
                tiers[pid] = 2
        order = lambda names: sorted(names, key=lambda n: (-self._count[n], n))
        return {"tiers": tiers, "building": order(shared) + order(alone - shared),
                "places": sorted(_PLACE[w][0] for w in tplaces), "regions": sorted(regions)}


def rank(text: str, library: list[dict]) -> dict:
    return Places(library).rank(text)


def text(candidate: dict) -> str:
    """What a photo says about its place: its title and categories."""
    return " ".join([candidate.get("title") or ""] + list(candidate.get("categories") or []))
