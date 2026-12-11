from khatem import records


def test_every_placed_record_by_year():
    r = records.records("data10/P002B")
    assert [x["years"] for x in r] == [[1105, 1118], [1211, 1211], None, None]
    assert [x["region"] for x in r] == ["Iran", "Egypt", "Central Asia", "Tunisia"]
    assert r[1]["place"] == "Imam al-Shafi'i, Cairo, Egypt" and r[1]["at"] == records.point("Cairo", "Egypt")


def test_a_place_counts_only_in_its_own_region():
    fez = records.point("Fes", "Morocco")
    assert fez is not None and records.point("Bou Inania Madrasah, Fez, Morocco", "Morocco") == fez
    assert records.point("No location, Egypt", "Egypt") is None and records.point("Fez", "Spain") is None


def test_every_gazetteer_place_lies_in_its_region():
    for name, lat, lon, region in records.gazetteer():
        s, n, w, e = records.BOXES[region]
        assert s <= lat <= n and w <= lon <= e, name
