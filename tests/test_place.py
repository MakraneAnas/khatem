from khatem.photos import place

LIB = [{"id": "a/1", "title": "Bou Inania Madrasah, Fez", "regions": ["Morocco"]},
       {"id": "a/2", "title": "Royal Palace, Fez", "regions": ["Morocco"]},
       {"id": "a/3", "title": "Tomb of Moulay Ishmael, Meknes", "regions": ["Morocco"]},
       {"id": "a/4", "title": "Alhambra, Salon de Comares", "regions": ["Spain"]},
       {"id": "a/5", "title": "Roman mosaic, Ostie", "regions": ["Roman floors"]},
       {"id": "a/6", "title": "Floor tiles, Bou Inania Madrasah", "regions": ["Morocco"]}]

def test_words_ignore_accents_case_and_spelling():
    assert place.words("Médersa Bou-Inania, Fès") == place.words("madrassa bou inania fez")

def test_a_photo_of_a_documented_building_puts_its_patterns_first():
    r = place.rank("File:Zellij in the Bou Inania Madrasa, Fes.jpg Main courtyard of the Bou Inania Madrasa, Fes", LIB)
    assert r["tiers"] == {"a/1": 0, "a/2": 1, "a/3": 2, "a/6": 0}
    assert (r["building"], r["places"], r["regions"]) == (["Bou Inania Madrasah, Fez", "Bou Inania Madrasah"], ["fez"], ["Morocco"])

def test_another_spelling_of_the_same_name_still_matches():
    assert place.rank("Tomb antechamber of the Mausoleum of Moulay Ismail", LIB)["tiers"] == {"a/3": 0}

def test_a_common_name_counts_only_with_its_city():
    assert place.rank("Royal Palace of Rabat, Morocco", LIB)["tiers"] == {"a/1": 2, "a/2": 2, "a/3": 2, "a/6": 2}
    r = place.rank("Zellij in the Royal Palace of Fez", LIB)
    assert (r["tiers"], r["building"]) == ({"a/1": 1, "a/2": 0, "a/3": 2, "a/6": 2}, ["Royal Palace, Fez"])

def test_a_building_of_the_same_name_in_another_city_is_another_building():
    r = place.rank("Zellij in Bou Inania Madrasa, Meknes", LIB)
    assert (r["tiers"], r["building"]) == ({"a/1": 2, "a/2": 2, "a/3": 1, "a/6": 0}, ["Bou Inania Madrasah"])

def test_a_room_of_the_alhambra_is_the_alhambra():
    r = place.rank("Azulejos in the Salón de Comares", LIB)
    assert (r["tiers"], r["building"]) == ({"a/4": 0}, ["Alhambra"])

def test_a_photo_with_no_known_place_changes_nothing():
    assert place.rank("Plaque décorative", LIB)["tiers"] == {}

def test_words_that_name_no_building_never_make_a_match():
    lib = [{"id": "b/1", "title": "Fountain from Fez", "regions": ["Morocco"]},
           {"id": "b/2", "title": "A window in the Great Mosque, Damascus", "regions": ["Syria"]},
           {"id": "b/3", "title": "Tile Museum", "regions": ["Turkey"]}]
    r = place.rank("Tile panel from a window. Images from Wiki Loves Monuments 2019", lib)
    assert (r["tiers"], r["building"]) == ({}, [])

def test_one_building_gets_one_name_whether_or_not_the_photo_names_its_city():
    lib = [{"id": f"m/{i}", "title": "Tomb of Moulay Ishmael, Meknes", "regions": ["Morocco"]} for i in range(3)] + \
          [{"id": "m/9", "title": "Mausoleum of Moulay Ismail", "regions": ["Morocco"]}]
    first = lambda text: place.rank(text, lib)["building"][0]
    assert first("Tomb antechamber of the Mausoleum of Moulay Ismail") == first("Mausoleum of Moulay Ismail, Meknes") \
        == "Tomb of Moulay Ishmael, Meknes"

def test_any_photo_naming_the_alhambra_is_the_alhambra_but_granada_alone_is_not():
    r = place.rank("Azulejos in the Alhambra", LIB)
    assert (r["tiers"], r["building"]) == ({"a/4": 1}, ["Alhambra"])
    r = place.rank("Albaicín, Granada", LIB)
    assert (r["tiers"], r["building"]) == ({"a/4": 1}, [])

def test_whether_a_record_names_the_very_building():
    yes = [("Tomb of Moulay Ishmael, Meknes", "Mausoleum of Moulay Ismail, Meknes, Morocco"), ("Alcazar, Seville", "Alcazar of Seville, Hall of the Ambassors"),
           ("Royal Palace, Fez", "Royal Palace, Fez, Morocco"), ("Alhambra", "Alhambra, Sala de los Reyes")]
    no = [("Tomb of Moulay Ishmael, Meknes", "Moulay Ishmael Mosque, Fez, Morocco"),   # the same name in another city
          ("Royal Palace, Fez", "Fez, Morocco"), ("Royal Palace, Fez", "Royal Palace, Rabat, Morocco"), ("Alcazar, Seville", "Museum, Seville"),
          ("Moulay Idriss Zaouia, Fez", "Fez, Morocco"), ("Ben Youssef Madrasah, Marrakesh", "Museum of Marrakesh")]
    assert [place.names(*x) for x in yes + no] == [True] * len(yes) + [False] * len(no)
