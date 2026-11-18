def test_gv001_reference_calculation():
    # Reference calculation: 100 L, 10 kg DM, 20% DM in all three biomasses.
    total_dm = 10
    assert total_dm * 0.60 / 0.20 == 30
    assert total_dm * 0.25 / 0.20 == 12.5
    assert total_dm * 0.15 / 0.20 == 7.5
