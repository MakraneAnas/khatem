"""Give every sighting a region and a culture, then find the patterns that crossed the Mediterranean.

usage: python -I classify.py <out folder>      reads patterns.csv and sightings.csv, writes located.csv
"""
import re, sys

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
D = sys.argv[1]
p = pd.read_csv(f"{D}/patterns.csv").set_index("id")
s = pd.read_csv(f"{D}/sightings.csv")
s["place"] = s.place.fillna("")
# dates in the catalogue that are Islamic-calendar years written as Christian ones, or typos: (building, written year) -> real year
FIX = {("Charbagh Madrasah", 1122): 1710, ("Azem Palace", 1163): 1749, ("Kasehgaran Madrasah", 1105): 1694, ("Oljaito's Mausoleum", 1613): 1313}
def right_year(place, y):
    for (b, w), real in FIX.items():
        if y == w and b.lower() in place.lower(): return float(real)
    return y
s["y0"] = [right_year(a, b) for a, b in zip(s.place, s.y0)]; s["y1"] = [right_year(a, b) for a, b in zip(s.place, s.y1)]



# Roman mosaic towns in the catalogue (French spellings, typos included) -> modern country
ROMAN = {
    "Morocco": "Volubilis",
    "Algeria": "Cherchel|Djemila|Hippone|Annaba|Lambese|Tazoult|Tebessa|Timgad|Tipasa|M'rikeb Thala|Setif|Algeria|Caesarea of Mauretania|Cuicul|Guelma|Skikda|Constantine",
    "Tunisia": "Acholla|Carthage|Djebel|Dougga|El Jem|El-Jem|Sfax|Sousse|Thina|Thuburbo|Thurburbo|Utique|Utica|Tunisia|Bulla Regia|Kelibia|Korba|Nabeul|Mactar|Gightis|Sbeitla|Hadrumet|Thysdrus|Oudna|Kourba|Gafsa|Haidra|Sidi",
    "Libya": "Cyrene|Sabratha|Lepcis|Leptis|Zliten|Libya|Ptolemais|Tripoli",
    "Egypt": "Bawit|Egypt|Alexandri",
    "Palestine, Israel, Jordan": "Palestine|Caesarea|Cesaree|Jericho|Mafjar|Jerash|Gerasa|Madaba|Jordan|Israel|Beth|Nebo|Shavei|Jerusalem",
    "Lebanon": "Zahrani|Lebanon|Beyrouth|Beirut|Baalbek|Byblos|Tyr\\b",
    "Syria": "Apamee|Apamea|Syria|Palmyr|Houarte",
    "Turkey": "Antioche|Antioch|Ephese|Ephesus|Pergame|Xanthos|Daphne|Seleucie|Turkey|Sardes|Sardis|Anemurium|Tarse|Constantinople|Istanbul",
    "Cyprus": "Paphos|Haghia Trias|Cyprus|Kourion|Salamine|Salamis",
    "Greece": "Corinthe|Corinth|Delphes|Eressos|Rhodes|Greece|Athenes|Athens|Olympie|Thessaloni|Nikopolis|Nicopolis|Kos\\b|Delos|Argos|Sparte|Philippes|Crete|Cnossos|Knossos|Chania|Kisamos|Epidaur|Patras|Mytilene|Samos|Kenchreai",
    "Albania": "Saranda|Butrint|Albania",
    "Croatia": "Marusinac|Porec|Pula|Split|Salone|Salona|Croatia",
    "Italy": "Rame and|Catane|Catania|Aquilee|Aquitee|Aquileia|Bologne|Campanie|Canosa|Castrum Novum|Grado|Itlay|Italy|Lucus Feroniae|Ostie|Ostia|Piazza Armerina|Pompe|Ravenne|Ravenna|Rome|Russi|Serravalle|Trieste|Zagarolo|Tivoli|Hadrian|Herculanum|Stabies|Desenzano|Verone|Brescia|Sicily|Syracuse|Este\\b|Rimini|Faenza|Milan|Pesaro|Naples|Palestrina|Preneste|Tusculum|Anzio|Sarsina|Cremone|Casale|Concordia|Nora\\b|Sardaigne|Sassari|Solunt|Privernum|Baccano|Boscoreale",
    "Spain": "Badalona|Barcelone|Hellin|Italica|Lebrija|Liedena|Merida|Pedrosa|Quesada|Villafranca|Spain|Ampurias|Emporiae|Tarragone|Saragosse|Seville|Cordoue|Carranque|Elche|Cuevas|Navatejera|Sagonte|Pampelune|Arellano|Ramalete|Tudela|Complutum|Calpe|Tolede|Toledo",
    "Portugal": "Torre de Palma|Portugal|Conimbriga|Milreu",
    "France": "Amiens|At.?ricourt|Labastide|\\bAnse\\b|Autun|Bavay|Besancon|Biches|Bordeaux|Clerval|France|Larresingle|Loupain|Loupian|Lyon|Montcaret|Montmorot|Orange|Ouzouer|Pont-Chevron|Paisy|Perigueux|Reims|Romain-en.Gal|Colombe|Marguerite|Margarerite|\\bSens\\b|Vaison|Vienne|Nimes|Arles|Aix|Narbonne|Frejus|Seviac|Valentine|Lescar|Jurancon|Plassac|Nerac|Saint-Cricq|Auch|Sorde|Bielle|Taron|Toulouse|Metz|Glanum|Nizy|Lillebonne|Blanzy|Mienne|Vinon|Marseille",
    "other Europe": "Bous|Colchester|Somerset|Yorks|Hemsworth|Salzbourg|Tacherting|Treves|Yvonand|UK\\b|England|Orbe|Avenches|Nennig|Cologne|Virunum|Cirencester|Fishbourne|Britain|Bignor|Verulam|Silchester|Woodchester|Aquincum|Bad Kreuznach|Luxemb|Hungary|Zofingen|Munzach|Oberweningen|Bulgaria|Hissar|Romania|Serbia|Macedonia|Stobi|Heraclea",
}
# everything else: the country word in the text
AREA = [
    ("Morocco", r"Moroc+o|Morrocc?o|Morrocan|Meknes|\bFez\b|Marrakesh|Rabat\b|Casablanca|Tetouan|Tinmal|Taroudan"),
    ("Spain", r"Spain|Alhambra|Cordova|Cordoba|Seville|Alcazar|Granada|Toledo|Mudejar ceiling"),
    ("Portugal", r"Portugal|Sintra|Lisbon|Evora"),
    ("Algeria", r"Algeria|Tlemcen|Bougie|Bani Hammad"),
    ("Tunisia", r"Tunisia|Kairouan|Mahdia"),
    ("Libya", r"Libya"),
    ("Egypt", r"Egypt|Cairo|Mamluk|Bawit|qaisun|Qeycoun|bait al-shalabi|Beyt el-Tcheleby|Bordeyny"),
    ("Palestine, Israel, Jordan", r"Palestine|Jerusalem|Jericho|Aqsa|Israel|Jordan|Hebron|Ramla"),
    ("Lebanon", r"Lebanon|Tripoli"),
    ("Syria", r"Syria|Damascus|Aleppo|Raqqa"),
    ("Cyprus", r"Cyprus"),
    ("Greece", r"Greece|Rhodes"),
    ("Balkans", r"Bosnia|Albania|Macedonia|Serbia|Croatia|Bulgaria"),
    ("Italy", r"Italy|Itlay|Sicily|Palermo|\bRome\b|Pisa\b|Venice|Ravenna|Florence|Monreale|Amalfi|Ravello"),
    ("France", r"France"),
    ("Turkey", r"Turkey|Istanbul|Topkapi|Konya|Kayseri|Malatya|Edirne|Bursa|Ottman"),
    ("Iraq", r"Iraq|Baghdad|Samarra"),
    ("Iran", r"\bIran\b|\bIra\b|Persia|Isfahan"),
    ("Central Asia", r"Central Asia|Uzbekistan|Afghanistan|Turkmenistan|Tashkent|Tash-K|Samarkand|Bukhara|Khiva|Azerbaijan|Georgia|Armenia"),
    ("India and Pakistan", r"India|Pakistan|Agra\b|Delhi|Fatehpur"),
    ("other", r"UK\b|England|China|Japan|Netherl|Poland|Russia|Yemen|Saudi|Timbuktu|Abu Dhabi|Hungary|Ireland|Germany|USA"),
]
MED_ISLAMIC = ["Morocco", "Spain", "Portugal", "Algeria", "Tunisia", "Libya", "Egypt", "Palestine, Israel, Jordan", "Lebanon", "Syria", "Turkey", "Cyprus", "Greece", "Balkans"]

rows, unk = [], {}
for r in s.itertuples():
    if not r.place:
        continue
    roman = r.source == "balmelle" or bool(re.search(r"\broman\b", r.place, re.I)) and not re.search(r"Romanesque", r.place)
    if roman:
        txt = re.sub(r"(?i)roman mosaics?,?", "", r.place)
        hit = [c for c, rx in ROMAN.items() if re.search(rx, txt)]
        if not hit:
            unk[txt.strip()] = unk.get(txt.strip(), 0) + 1
        for c in hit or ["unknown"]:
            rows.append((r.id, "Roman", c, r.place, r.source, r.y0, r.y1, r.date))
    else:
        late = bool(re.search(r"Bawit", r.place)) or (pd.notna(r.y1) and r.y1 <= 660 and r.y1 > 0)
        found = [(m.end(), c) for c, rx in AREA for m in re.finditer(rx, r.place, re.I if c == "Egypt" else 0)]
        if found:
            # the last country named before the first full stop, as in 'al-Azhar mosque, Cairo, Egypt. Wooden door'
            head = re.split(r"\.\s", r.place)[0]
            h = [(e, c) for e, c in found if e <= len(head)] or found
            reg = max(h)[1]; t = r.place
            if late: cul = "Late Antique"
            elif re.search(r"Egyptian, |[Mm]ummy|king stood", t): cul = "Ancient Egypt"
            elif re.search(r"Byzantine|Hagia Sophia|Marble pavement", t) and reg in ("Italy", "Turkey", "Greece"): cul = "Byzantine"
            elif re.search(r"Coptic|Hanging Church|Saint Barbara", t): cul = "Coptic"
            elif reg == "Italy": cul = "medieval Italy"
            elif reg in ("other", "France") or re.search(r"Fishbourne|Chedworth", t): cul = "elsewhere"
            else: cul = "Islamic"
            rows.append((r.id, cul, reg, t, r.source, r.y0, r.y1, r.date))
L = pd.DataFrame(rows, columns=["id", "culture", "region", "place", "source", "y0", "y1", "date"])
L.to_csv(f"{D}/located.csv", index=False, encoding="utf-8")
print(len(L), "located sightings of", L.id.nunique(), "patterns; places with no region:", int((s.place != "").sum() - s[s.place != ""].index.size + (s.place != "").sum() - L.drop_duplicates(["id", "place", "source"]).shape[0]))
print("Roman towns not recognised:", unk)
print("\nsightings by culture and region\n", L.groupby(["culture", "region"]).agg(patterns=("id", "nunique"), sightings=("id", "size")).sort_values(["culture", "patterns"], ascending=[True, False]).to_string())

isl = L[L.culture.isin(["Islamic", "Coptic"])]; old = L[L.culture.isin(["Roman", "Late Antique", "Ancient Egypt", "Byzantine"])]
both = sorted(set(isl.id) & set(old.id))
rom = L[L.culture == "Roman"]; it = L[L.culture == "medieval Italy"]
print("\npatterns seen in antiquity (Egypt, Rome, Late Antique, Byzantine):", old.id.nunique(), "; also in Islamic-era buildings:", len(both))
print("Roman:", rom.id.nunique(), "; also Islamic:", len(set(rom.id) & set(isl.id)), "; also medieval Italy:", len(set(rom.id) & set(it.id)))
print("medieval Italy:", it.id.nunique(), "; also Islamic:", len(set(it.id) & set(isl.id)))
for i in sorted(set(rom.id) & set(isl.id)):
    x = L[L.id == i]; a, b = x[x.culture == "Roman"], x[x.culture.isin(["Islamic", "Coptic"])].sort_values("y0")
    print(f"   {i}: Roman {'; '.join(a.place.str[:34])}  ->  " + "; ".join(f"{'' if pd.isna(z.y0) else int(z.y0)} {z.place[:40]}" for z in b.head(4).itertuples()))
med = L[L.region.isin(MED_ISLAMIC + ["Italy", "France", "Croatia", "Albania"])]
n = med.groupby("id").region.nunique().sort_values(ascending=False)
print("\nmost widely recorded around the Mediterranean:")
for i in n.index[:14]:
    x = L[L.id == i]; e = x[x.y0.notna()].sort_values("y0").head(6)
    print(f"  {i} [{p.loc[i, 'title']}] {n[i]} regions | Roman: {sorted(x[x.culture == 'Roman'].region.unique())} |", "; ".join(f"{int(a.y0)} {a.place[:38]}" for a in e.itertuples()))
