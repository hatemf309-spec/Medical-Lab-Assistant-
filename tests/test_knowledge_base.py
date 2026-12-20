from backend.medical_data import LAB_TESTS, find_tests, references_for


def test_all_six_required_tests_exist():
    assert set(LAB_TESTS) == {"cbc", "hemoglobin", "glucose", "esr", "vitamin_d", "cholesterol"}


def test_every_entry_links_to_medlineplus_https():
    for t in LAB_TESTS.values():
        assert t.url.startswith("https://medlineplus.gov/lab-tests/")


def test_no_reference_ranges_stored():
    # The assistant must not ship invented/unsourced numeric ranges.
    for t in LAB_TESTS.values():
        text = " ".join([t.purpose, t.what_it_measures, t.sample, *t.notes])
        assert "mg/dL" not in text and "g/dL" not in text and "mm/hr" not in text


def test_alias_matching_and_word_boundaries():
    assert [t.key for t in find_tests("what is a sed rate?")] == ["esr"]
    assert [t.key for t in find_tests("my HGB result")] == ["hemoglobin"]
    assert find_tests("the thumb hurts") == []  # 'hb' must not match inside words
    assert {t.key for t in find_tests("compare CBC and ESR")} == {"cbc", "esr"}


def test_references_shape():
    refs = references_for(find_tests("cholesterol"))
    assert refs[0]["source"].startswith("MedlinePlus")
