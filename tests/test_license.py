from fontTools.ttLib import TTFont

from noodle import save, scan

OFL = (
    "This Font Software is licensed under the SIL Open Font License, Version 1.1. "
    "This license is available with a FAQ at: http://scripts.sil.org/OFL"
)


def test_catalog_entry_reports_license_and_embedding_flag(fixture_site):
    with scan(f"{fixture_site}/license.html") as catalog:
        [entry] = catalog.entries

    assert entry.metadata.license == OFL
    assert entry.metadata.license_url == "http://scripts.sil.org/OFL"
    assert entry.metadata.fs_type == 0x0104
    assert entry.metadata.fs_type_label == "Preview & Print, no subsetting"


def test_license_edits_and_installable_flag_are_written(fixture_site, tmp_path):
    with scan(f"{fixture_site}/license.html") as catalog:
        [entry] = catalog.entries
        edits = {
            "license": "Licensed to me",
            "license_url": "https://example.com/license",
            "fs_type": "0",
        }
        [path] = save(
            catalog, selection=[entry.id], edits={entry.id: edits}, format="desktop", dest=tmp_path
        )

    font = TTFont(path)
    assert font["name"].getDebugName(13) == "Licensed to me"
    assert font["name"].getDebugName(14) == "https://example.com/license"
    assert font["OS/2"].fsType == 0


def test_saving_without_edits_keeps_license_and_embedding_flag(fixture_site, tmp_path):
    with scan(f"{fixture_site}/license.html") as catalog:
        [entry] = catalog.entries
        [path] = save(catalog, selection=[entry.id], edits={}, format="web", dest=tmp_path)

    font = TTFont(path)
    assert font["name"].getDebugName(13) == OFL
    assert font["OS/2"].fsType == 0x0104
