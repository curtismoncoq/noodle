from noodle import scan


def test_entry_groups_mapped_code_points_by_unicode_block(fixture_site):
    with scan(f"{fixture_site}/glyphs.html") as catalog:
        [entry] = catalog.entries
        blocks = [(b.name, b.code_points) for b in entry.blocks]

    # Fixture is Inter subset to U+0020-007E and U+00A0-00FF (Inter has no
    # U+00AD soft hyphen). Its alternates and ligature glyphs have no code
    # point and must not appear.
    assert blocks == [
        ("Basic Latin", list(range(0x20, 0x7F))),
        ("Latin-1 Supplement", [cp for cp in range(0xA0, 0x100) if cp != 0xAD]),
    ]
