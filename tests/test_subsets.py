"""Unicode-range subsets of one face: grouped on scan, merged on save."""

import io
import warnings

import pytest
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.subset import Options as SubsetOptions
from fontTools.subset import Subsetter
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables as ot
from fontTools.varLib.instancer import instantiateVariableFont

from noodle import NoodleWarning, save, scan
from noodle.merge import merge_fonts
from conftest import FIXTURES

SUBSETS = ["A", "B", "C"]


def test_scan_groups_unicode_range_subsets_into_one_entry(fixture_site):
    with scan(f"{fixture_site}/subsets.html") as catalog:
        assert len(catalog.entries) == 1
        entry = catalog.entries[0]
        assert sorted(entry.source_urls) == [
            f"{fixture_site}/fonts/Inter-Regular-subset-{n}.woff2" for n in SUBSETS
        ]
        assert entry.names.family == "Inter"
        assert entry.names.style == "Regular"
        assert entry.error is None
        # The glyph table previews the group's combined coverage.
        assert [b.name for b in entry.blocks] == ["Basic Latin"]
        assert entry.blocks[0].code_points == list(range(0x20, 0x7F))


def _cmap_union(*fonts: TTFont) -> set[int]:
    return set().union(*(f.getBestCmap() for f in fonts))


def test_save_merges_subset_group_into_one_font_covering_their_union(fixture_site, tmp_path):
    subsets = [TTFont(FIXTURES / "fonts" / f"Inter-Regular-subset-{n}.woff2") for n in SUBSETS]

    with scan(f"{fixture_site}/subsets.html") as catalog:
        ids = [e.id for e in catalog.entries]
        paths = save(catalog, selection=ids, edits={}, format="desktop", dest=tmp_path)

    assert paths == [tmp_path / "Inter" / "Inter-Regular.ttf"]
    merged = TTFont(paths[0])
    assert set(merged.getBestCmap()) == _cmap_union(*subsets)
    assert set(merged.getBestCmap()) == set(range(0x20, 0x7F))
    assert merged["name"].getDebugName(1) == "Inter"


def test_save_falls_back_to_separate_subset_files_when_merge_fails(
    fixture_site, tmp_path, monkeypatch
):
    def broken_merge(self, fonts):
        raise ValueError("merge exploded")

    monkeypatch.setattr("fontTools.merge.Merger.merge", broken_merge)

    with scan(f"{fixture_site}/subsets.html") as catalog:
        ids = [e.id for e in catalog.entries]
        with pytest.warns(NoodleWarning, match="merge exploded"):
            paths = save(catalog, selection=ids, edits={}, format="desktop", dest=tmp_path)

    assert paths == [
        tmp_path / "Inter" / "Inter-Regular.ttf",
        tmp_path / "Inter" / "Inter-Regular-2.ttf",
        tmp_path / "Inter" / "Inter-Regular-3.ttf",
    ]
    saved = [TTFont(p) for p in paths]
    subsets = [TTFont(FIXTURES / "fonts" / f"Inter-Regular-subset-{n}.woff2") for n in SUBSETS]
    assert sorted(len(f.getBestCmap()) for f in saved) == sorted(
        len(f.getBestCmap()) for f in subsets
    )
    assert _cmap_union(*saved) == _cmap_union(*subsets)


def _outline_and_metrics(font: TTFont, cp: int):
    gname = font.getBestCmap()[cp]
    glyph_set = font.getGlyphSet()
    pen = DecomposingRecordingPen(glyph_set)
    glyph_set[gname].draw(pen)
    return pen.value, font["hmtx"][gname]


def _subset_variable(unicodes: list[int], layout_features: list[str] = ["*"]) -> TTFont:
    font = TTFont(FIXTURES / "fonts" / "InterVariable.woff2")
    subsetter = Subsetter(SubsetOptions(layout_features=layout_features))
    subsetter.populate(unicodes=unicodes)
    subsetter.subset(font)
    buf = io.BytesIO()
    font.save(buf)
    buf.seek(0)
    return TTFont(buf)


def _kern_pairs(font: TTFont) -> dict[tuple[int, int], int]:
    pairs: dict[tuple[int, int], int] = {}
    if "GPOS" not in font or not font["GPOS"].table.LookupList:
        return pairs
    rev_cmap = {g: cp for cp, g in (font.getBestCmap() or {}).items()}
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for st in lookup.SubTable:
            if lookup.LookupType == 9:
                st = st.ExtSubTable
            if getattr(st, "Format", None) == 1 and hasattr(st, "PairSet"):
                for g1, pset in zip(st.Coverage.glyphs, st.PairSet):
                    for pv in pset.PairValueRecord:
                        if g1 in rev_cmap and pv.SecondGlyph in rev_cmap:
                            val = getattr(pv.Value1, "XAdvance", 0) if pv.Value1 else 0
                            if val:
                                pairs[(rev_cmap[g1], rev_cmap[pv.SecondGlyph])] = val
            elif getattr(st, "Format", None) == 2 and hasattr(st, "ClassDef1"):
                c1, c2 = st.ClassDef1.classDefs, st.ClassDef2.classDefs
                for g1 in st.Coverage.glyphs:
                    if g1 not in rev_cmap:
                        continue
                    cl1 = c1.get(g1, 0)
                    for g2, cp2 in rev_cmap.items():
                        rec = st.Class1Record[cl1].Class2Record[c2.get(g2, 0)]
                        val = getattr(rec.Value1, "XAdvance", 0) if rec.Value1 else 0
                        if val:
                            pairs[(rev_cmap[g1], cp2)] = val
    return pairs


def test_variable_subsets_merge_into_one_variable_font(fixture_site, tmp_path):
    subsets = [
        TTFont(FIXTURES / "fonts" / f"InterVariable-subset-{n}.woff2") for n in ("A", "B")
    ]
    with scan(f"{fixture_site}/variable-subsets.html") as catalog:
        [entry] = catalog.entries
        assert len(entry.subsets) == 2
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", NoodleWarning)
            paths = save(catalog, selection=[entry.id], edits={}, format="desktop", dest=tmp_path)

    assert not caught
    assert len(paths) == 1
    merged = TTFont(paths[0])
    merged.ensureDecompiled()
    for tag in ("fvar", "avar", "STAT", "MVAR", "gvar", "HVAR"):
        assert tag in merged
    assert set(merged.getBestCmap()) == _cmap_union(*subsets)

    for loc in ({"wght": 100, "opsz": 14}, {"wght": 700, "opsz": 24}, {"wght": 900, "opsz": 32}):
        inst_merged = instantiateVariableFont(merged, loc, inplace=False)
        for subset in subsets:
            inst_subset = instantiateVariableFont(subset, loc, inplace=False)
            for cp in inst_subset.getBestCmap():
                assert _outline_and_metrics(inst_merged, cp) == _outline_and_metrics(
                    inst_subset, cp
                )


def test_variable_merge_preserves_gdef_varstore_and_variable_kerning():
    # Split InterVariable with full layout features (GDEF v1.3 VarStore + variable GPOS kern),
    # plus a subset with no GDEF at all to exercise asymmetric GDEF merging.
    sub_a = _subset_variable(list(range(0x20, 0x41)))
    sub_b = _subset_variable([0x20] + list(range(0x41, 0x61)))
    sub_c = _subset_variable([0x20] + list(range(0x61, 0x7F)), layout_features=[])
    if "GDEF" in sub_c:
        del sub_c["GDEF"]

    merged = merge_fonts([sub_a, sub_b, sub_c])
    buf = io.BytesIO()
    merged.save(buf)
    buf.seek(0)
    reloaded = TTFont(buf)
    reloaded.ensureDecompiled()

    assert reloaded["GDEF"].table.Version >= 0x00010003
    assert reloaded["GDEF"].table.VarStore is not None
    assert set(reloaded.getBestCmap()) == set(range(0x20, 0x7F))

    for loc in ({"wght": 100, "opsz": 14}, {"wght": 400, "opsz": 14}, {"wght": 900, "opsz": 32}):
        inst_m = instantiateVariableFont(reloaded, loc, inplace=False)
        kern_m = _kern_pairs(inst_m)
        assert kern_m  # sanity: variable kerning is actually present
        for sub in (sub_a, sub_b, sub_c):
            inst_s = instantiateVariableFont(sub, loc, inplace=False)
            for cp in inst_s.getBestCmap():
                assert _outline_and_metrics(inst_m, cp) == _outline_and_metrics(inst_s, cp)
            for pair, val in _kern_pairs(inst_s).items():
                assert kern_m.get(pair) == val


def test_variable_merge_preserves_gsub_feature_variations():
    def with_rvrn(font: TTFont, src_glyph: str, dst_glyph: str) -> TTFont:
        gsub = font["GSUB"].table
        subtable = ot.SingleSubst()
        subtable.mapping = {src_glyph: dst_glyph}
        lookup = ot.Lookup()
        lookup.LookupType = 1
        lookup.LookupFlag = 0
        lookup.SubTable = [subtable]
        lookup.SubTableCount = 1
        if gsub.LookupList is None:
            gsub.LookupList = ot.LookupList()
            gsub.LookupList.Lookup = []
        lookup_idx = len(gsub.LookupList.Lookup)
        gsub.LookupList.Lookup.append(lookup)
        gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)

        if gsub.FeatureList is None:
            gsub.FeatureList = ot.FeatureList()
            gsub.FeatureList.FeatureRecord = []
        feat_rec = ot.FeatureRecord()
        feat_rec.FeatureTag = "rvrn"
        feat_rec.Feature = ot.Feature()
        feat_rec.Feature.FeatureParams = None
        feat_rec.Feature.LookupListIndex = []
        feat_rec.Feature.LookupCount = 0
        feat_idx = len(gsub.FeatureList.FeatureRecord)
        gsub.FeatureList.FeatureRecord.append(feat_rec)
        gsub.FeatureList.FeatureCount = len(gsub.FeatureList.FeatureRecord)
        if gsub.ScriptList is None or not gsub.ScriptList.ScriptRecord:
            sr = ot.ScriptRecord()
            sr.ScriptTag = "DFLT"
            sr.Script = ot.Script()
            sr.Script.DefaultLangSys = ot.LangSys()
            sr.Script.DefaultLangSys.LookupOrder = None
            sr.Script.DefaultLangSys.ReqFeatureIndex = 0xFFFF
            sr.Script.DefaultLangSys.FeatureIndex = []
            sr.Script.DefaultLangSys.FeatureCount = 0
            sr.Script.LangSysRecord = []
            sr.Script.LangSysCount = 0
            gsub.ScriptList = ot.ScriptList()
            gsub.ScriptList.ScriptRecord = [sr]
            gsub.ScriptList.ScriptCount = 1
        ls = gsub.ScriptList.ScriptRecord[0].Script.DefaultLangSys
        ls.FeatureIndex.append(feat_idx)
        ls.FeatureCount = len(ls.FeatureIndex)

        cond = ot.ConditionTable()
        cond.Format = 1
        cond.AxisIndex = 1  # wght in InterVariable (opsz=0, wght=1)
        cond.FilterRangeMinValue = 0.5
        cond.FilterRangeMaxValue = 1.0
        cond_set = ot.ConditionSet()
        cond_set.ConditionTable = [cond]
        cond_set.ConditionCount = 1

        srec = ot.FeatureTableSubstitutionRecord()
        srec.FeatureIndex = feat_idx
        srec.Feature = ot.Feature()
        srec.Feature.FeatureParams = None
        srec.Feature.LookupListIndex = [lookup_idx]
        srec.Feature.LookupCount = 1
        fts = ot.FeatureTableSubstitution()
        fts.Version = 0x00010000
        fts.SubstitutionRecord = [srec]
        fts.SubstitutionCount = 1

        fvr = ot.FeatureVariationRecord()
        fvr.ConditionSet = cond_set
        fvr.FeatureTableSubstitution = fts
        fv = ot.FeatureVariations()
        fv.Version = 0x00010000
        fv.FeatureVariationRecord = [fvr]
        fv.FeatureVariationCount = 1
        gsub.FeatureVariations = fv
        gsub.Version = 0x00010001
        return font

    sub_a = with_rvrn(_subset_variable([0x20, ord("A"), ord("B")], layout_features=[]), "A", "B")
    sub_b = with_rvrn(_subset_variable([0x20, ord("a"), ord("b")], layout_features=[]), "a", "b")

    merged = merge_fonts([sub_a, sub_b])
    buf = io.BytesIO()
    merged.save(buf)
    buf.seek(0)
    reloaded = TTFont(buf)
    reloaded.ensureDecompiled()

    gsub = reloaded["GSUB"].table
    assert gsub.Version == 0x00010001
    assert gsub.FeatureVariations is not None
    assert len(gsub.FeatureVariations.FeatureVariationRecord) == 1
    [fvr] = gsub.FeatureVariations.FeatureVariationRecord
    [srec] = fvr.FeatureTableSubstitution.SubstitutionRecord
    assert gsub.FeatureList.FeatureRecord[srec.FeatureIndex].FeatureTag == "rvrn"
    merged_map = {}
    for lidx in srec.Feature.LookupListIndex:
        for st in gsub.LookupList.Lookup[lidx].SubTable:
            merged_map.update(st.mapping)
    assert merged_map == {"A": "B", "a": "b"}
    assert all(fr.FeatureTag != "\x00\x00\x00\x00" for fr in gsub.FeatureList.FeatureRecord)


def test_variable_merge_handles_mixed_and_direct_hvar():
    sub_a = _subset_variable(list(range(0x20, 0x41)), layout_features=[])
    sub_b = _subset_variable(list(range(0x41, 0x61)), layout_features=[])
    # Drop HVAR from sub_b so its advance deltas must be recovered from gvar phantom points.
    del sub_b["HVAR"]

    merged = merge_fonts([sub_a, sub_b])
    buf = io.BytesIO()
    merged.save(buf)
    buf.seek(0)
    reloaded = TTFont(buf)

    assert "HVAR" in reloaded
    for loc in ({"wght": 100, "opsz": 14}, {"wght": 900, "opsz": 32}):
        inst_m = instantiateVariableFont(reloaded, loc, inplace=False)
        for sub in (sub_a, sub_b):
            inst_s = instantiateVariableFont(sub, loc, inplace=False)
            for cp in inst_s.getBestCmap():
                assert _outline_and_metrics(inst_m, cp) == _outline_and_metrics(inst_s, cp)


def test_variable_merge_rejects_incompatible_and_cff2_subsets():
    sub_a = _subset_variable([0x20, ord("A")], layout_features=[])
    sub_b = _subset_variable([0x20, ord("B")], layout_features=[])

    # Different fvar axis range
    bad_axes = _subset_variable([0x20, ord("B")], layout_features=[])
    bad_axes["fvar"].axes[0].maxValue = 99.0
    with pytest.raises(ValueError, match="incompatible axes"):
        merge_fonts([sub_a, bad_axes])

    # Different avar segment map
    bad_avar = _subset_variable([0x20, ord("B")], layout_features=[])
    bad_avar["avar"].segments["wght"] = {-1.0: -1.0, 0.0: 0.0, 0.5: 0.75, 1.0: 1.0}
    with pytest.raises(ValueError, match="incompatible avar"):
        merge_fonts([sub_a, bad_avar])

    # Static + variable mix
    static_font = TTFont(FIXTURES / "fonts" / "Inter-Regular-subset-A.woff2")
    with pytest.raises(ValueError, match="variable and static"):
        merge_fonts([sub_a, static_font])

    # CFF2 variable font
    sub_b["CFF2"] = newTable("CFF2")
    with pytest.raises(ValueError, match="CFF2"):
        merge_fonts([sub_a, sub_b])


def test_a_partial_copy_of_a_captured_face_folds_into_it(fixture_site):
    with scan(f"{fixture_site}/partial-copies.html") as catalog:
        [entry] = catalog.entries
        assert entry.source_urls == [
            f"{fixture_site}/fonts/InterVariable.woff2",
            f"{fixture_site}/fonts/InterVariable-subset-A.woff2",
        ]
        assert len(entry.blocks[0].code_points) == 95
