"""Merge font subsets, including TrueType variable-font subsets.

`fontTools.merge.Merger` handles static fonts (including GSUB/GPOS layout), but
silently drops variable-font tables (`fvar`, `avar`, `STAT`, `MVAR`, `gvar`,
`HVAR`, `VVAR`, `cvar`) and crashes on `GDEF.VarStore` and `FeatureVariations`.

Subsets of the same variable font share their designspace (`fvar`/`avar`), so we
can let `Merger` merge the static and layout tables while preserving and merging
the variation tables around it.
"""

from __future__ import annotations

import copy
from typing import Any

from fontTools.merge import Merger, Options
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables as ot
from fontTools.varLib import varStore as _varStore  # noqa: F401 - registers remap_device_varidxes
from fontTools.varLib.builder import buildVarData, buildVarIdxMap, buildVarRegion, buildVarStore

_NO_VARIATION_INDEX = ot.NO_VARIATION_INDEX
_IDENTITY_SEGMENT = {-1.0: -1.0, 0.0: 0.0, 1.0: 1.0}
_VAR_TABLES = ("fvar", "avar", "STAT", "MVAR", "gvar", "GVAR", "HVAR", "VVAR", "cvar")
_DEVICE_TABLES = ("GDEF", "GSUB", "GPOS", "BASE", "MATH", "JSTF")
_SENTINEL_FEATURE_TAG = "\x00\x00\x00\x00"


def merge_fonts(fonts: list[TTFont]) -> TTFont:
    """Merge `fonts` into one `TTFont`.

    Static fonts go straight to `fontTools.merge.Merger`. TrueType variable-font
    subsets with matching axes keep their variation tables (`fvar`, `avar`,
    `STAT`, `MVAR`, `gvar`, `HVAR`, `VVAR`, `cvar`, `GDEF.VarStore`, and
    `GSUB`/`GPOS` `FeatureVariations`). CFF2 and incompatible variable fonts
    raise `ValueError`.
    """
    if not any(tag in f for f in fonts for tag in ("fvar", "CFF2")):
        return Merger().merge(fonts)
    if any("CFF2" in f for f in fonts):
        raise ValueError("CFF2 variable-font subsets can't be merged")
    if not all("fvar" in f for f in fonts):
        raise ValueError("can't merge variable and static subsets")
    _validate_compatible(fonts)
    return _VariableMerger().merge(fonts)


def _axes_key(font: TTFont) -> list[tuple[str, float, float, float]]:
    return [(a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in font["fvar"].axes]


def _avar_key(font: TTFont) -> bytes | None:
    if "avar" not in font:
        return None
    avar = font["avar"]
    if getattr(avar, "majorVersion", 1) == 1 and all(
        not seg or seg == _IDENTITY_SEGMENT for seg in avar.segments.values()
    ):
        return None
    return avar.compile(font)


def _validate_compatible(fonts: list[TTFont]) -> None:
    base_axes = _axes_key(fonts[0])
    if any(_axes_key(f) != base_axes for f in fonts[1:]):
        raise ValueError("variable-font subsets have incompatible axes")
    if len({_avar_key(f) for f in fonts}) > 1:
        raise ValueError("variable-font subsets have incompatible avar tables")
    mvar_bytes = {f["MVAR"].compile(f) for f in fonts if "MVAR" in f}
    if len(mvar_bytes) > 1:
        raise ValueError("variable-font subsets have incompatible MVAR tables")


class _VarStoreMerger:
    """Combine multiple `VarStore`s sharing the same `fvar` axes into one."""

    def __init__(self, axis_count: int) -> None:
        self._axis_count = axis_count
        self._regions: list[Any] = []
        self._region_map: dict[tuple[tuple[float, float, float], ...], int] = {}
        self._buckets: dict[tuple[int, ...], list[tuple[int, list[list[int]]]]] = {}
        self._item_cache: dict[tuple[int, ...], dict[tuple[int, ...], int]] = {}
        self._var_data: list[tuple[tuple[int, ...], list[list[int]]]] = []

    def __bool__(self) -> bool:
        return bool(self._var_data)

    def intern_region(self, region: Any) -> int:
        key = tuple((a.StartCoord, a.PeakCoord, a.EndCoord) for a in region.VarRegionAxis)
        idx = self._region_map.get(key)
        if idx is None:
            idx = len(self._regions)
            self._region_map[key] = idx
            self._regions.append(copy.deepcopy(region))
        return idx

    def intern_item(self, region_indices: tuple[int, ...], deltas: tuple[int, ...]) -> int:
        cache = self._item_cache.setdefault(region_indices, {})
        existing = cache.get(deltas)
        if existing is not None:
            return existing
        buckets = self._buckets.setdefault(region_indices, [])
        if not buckets or len(buckets[-1][1]) >= 0xFFFF:
            outer = len(self._var_data)
            items: list[list[int]] = []
            self._var_data.append((region_indices, items))
            buckets.append((outer, items))
        outer, items = buckets[-1]
        inner = len(items)
        items.append(list(deltas))
        var_idx = (outer << 16) | inner
        cache[deltas] = var_idx
        return var_idx

    def zero_index(self) -> int:
        return self.intern_item((), ())

    def add(self, store: Any) -> dict[int, int]:
        if store.Format != 1:
            raise ValueError(f"unsupported VarStore format: {store.Format}")
        region_remap = [self.intern_region(r) for r in store.VarRegionList.Region]
        vmap: dict[int, int] = {_NO_VARIATION_INDEX: _NO_VARIATION_INDEX}
        for old_outer, vd in enumerate(store.VarData):
            new_regions = tuple(region_remap[r] for r in vd.VarRegionIndex)
            for old_inner, item in enumerate(vd.Item):
                vmap[(old_outer << 16) | old_inner] = self.intern_item(new_regions, tuple(item))
        return vmap

    def build(self) -> Any:
        region_list = ot.VarRegionList()
        region_list.RegionAxisCount = self._axis_count
        region_list.Region = self._regions
        region_list.RegionCount = len(self._regions)
        var_data = [buildVarData(list(regs), items, optimize=True) for regs, items in self._var_data]
        return buildVarStore(region_list, var_data)


def _condition_key(cond: Any) -> tuple:
    fmt = cond.Format
    if fmt == 1:
        return (1, cond.AxisIndex, cond.FilterRangeMinValue, cond.FilterRangeMaxValue)
    if fmt == 2:
        return (2, cond.VarIdx)
    if fmt in (3, 4):
        return (fmt, tuple(_condition_key(c) for c in cond.ConditionTable))
    if fmt == 5:
        return (5, _condition_key(cond.Condition))
    raise ValueError(f"unsupported ConditionTable format: {fmt}")


def _condition_set_key(cond_set: Any) -> tuple:
    if cond_set is None:
        return ()
    return tuple(_condition_key(c) for c in cond_set.ConditionTable)


def _first_langsys(script_list: Any) -> Any:
    if script_list is None:
        return None
    for sr in script_list.ScriptRecord:
        if sr.Script.DefaultLangSys is not None:
            return sr.Script.DefaultLangSys
        for lsr in sr.Script.LangSysRecord:
            if lsr.LangSys is not None:
                return lsr.LangSys
    return None


def _phantom_advance_varidx(
    store_merger: _VarStoreMerger,
    variations: list[Any],
    axis_tags: list[str],
    phantom_index: int,
) -> int:
    """Intern a glyph's gvar phantom advance delta into `store_merger`."""
    region_indices: list[int] = []
    deltas: list[int] = []
    for tv in variations:
        phantoms = tv.coordinates[-4:][phantom_index * 2 : phantom_index * 2 + 2]
        p0 = phantoms[0][phantom_index] if phantoms[0] is not None else 0
        p1 = phantoms[1][phantom_index] if phantoms[1] is not None else 0
        delta = p1 - p0
        if delta:
            region_indices.append(store_merger.intern_region(buildVarRegion(tv.axes, axis_tags)))
            deltas.append(delta)
    if not deltas:
        return store_merger.zero_index()
    return store_merger.intern_item(tuple(region_indices), tuple(deltas))


def _merge_metrics_var(
    tag: str,
    entries: list[tuple[list[str], Any, dict[str, list[Any]] | None]],
    axis_tags: list[str],
    glyph_order: list[str],
) -> Any:
    if not any(table is not None for _, table, _ in entries):
        return None
    optional_attrs: tuple[str, ...]
    if tag == "HVAR":
        primary_attr = "AdvWidthMap"
        optional_attrs = ("LsbMap", "RsbMap")
        phantom_index = 0
        table_cls = ot.HVAR
    else:
        primary_attr = "AdvHeightMap"
        optional_attrs = ("TsbMap", "BsbMap", "VOrgMap")
        phantom_index = 1
        table_cls = ot.VVAR

    active_optional = [
        attr
        for attr in optional_attrs
        if any(t is not None and getattr(t.table, attr, None) is not None for _, t, _ in entries)
    ]
    store_merger = _VarStoreMerger(len(axis_tags))
    merged_primary: dict[str, int] = {}
    merged_optional: dict[str, dict[str, int]] = {attr: {} for attr in active_optional}

    for f_order, table, gvar_vars in entries:
        if table is not None:
            vmap = store_merger.add(table.table.VarStore)
            idx_map = getattr(table.table, primary_attr, None)
            if idx_map is not None:
                for g in f_order:
                    raw = idx_map.mapping[g]
                    merged_primary[g] = (
                        store_merger.zero_index() if raw == _NO_VARIATION_INDEX else vmap[raw]
                    )
            else:  # direct GID mapping into VarData[0]
                for gid, g in enumerate(f_order):
                    merged_primary[g] = vmap.get(gid, store_merger.zero_index())
            for attr in active_optional:
                opt_map = getattr(table.table, attr, None)
                if opt_map is not None:
                    for g in f_order:
                        raw = opt_map.mapping[g]
                        merged_optional[attr][g] = (
                            store_merger.zero_index() if raw == _NO_VARIATION_INDEX else vmap[raw]
                        )
                else:
                    for g in f_order:
                        merged_optional[attr][g] = store_merger.zero_index()
        else:
            for g in f_order:
                variations = gvar_vars.get(g, []) if gvar_vars else []
                merged_primary[g] = _phantom_advance_varidx(
                    store_merger, variations, axis_tags, phantom_index
                )
            for attr in active_optional:
                for g in f_order:
                    merged_optional[attr][g] = store_merger.zero_index()

    out = newTable(tag)
    out.table = table_cls()
    out.table.Version = 0x00010000
    out.table.VarStore = store_merger.build()
    setattr(
        out.table,
        primary_attr,
        buildVarIdxMap([merged_primary[g] for g in glyph_order], glyph_order),
    )
    for attr in optional_attrs:
        if attr in merged_optional:
            setattr(
                out.table,
                attr,
                buildVarIdxMap([merged_optional[attr][g] for g in glyph_order], glyph_order),
            )
        else:
            setattr(out.table, attr, None)
    return out


class _VariableMerger(Merger):
    """Subclass of `fontTools.merge.Merger` that preserves variable-font tables."""

    def __init__(self) -> None:
        super().__init__(Options(drop_tables=list(_VAR_TABLES)))
        self._font_idx = 0
        self._fvar: Any = None
        self._avar: Any = None
        self._stat: Any = None
        self._mvar: Any = None
        self._cvar: Any = None
        self._gvar_variations: dict[str, list[Any]] = {}
        self._has_gvar = False
        self._hvar_entries: list[tuple[list[str], Any, dict[str, list[Any]] | None]] = []
        self._vvar_entries: list[tuple[list[str], Any, dict[str, list[Any]] | None]] = []
        self._gdef_store: _VarStoreMerger | None = None
        # tag -> list of (font_idx, condition_set, [(feat_tag, [Lookup, ...]), ...])
        self._fv_records: dict[str, list[tuple[int, Any, list[tuple[str, list[Any]]]]]] = {
            "GSUB": [],
            "GPOS": [],
        }
        # tag -> (font_idx, feat_tag) -> [Lookup, ...]
        self._default_feature_lookups: dict[str, dict[tuple[int, str], list[Any]]] = {
            "GSUB": {},
            "GPOS": {},
        }
        self._sentinels: dict[str, tuple[Any, Any, list[Any]]] = {}

    def _preMerge(self, font: TTFont) -> None:
        font_idx = self._font_idx
        self._font_idx += 1

        if self._fvar is None:
            self._fvar = font["fvar"]
            self._gdef_store = _VarStoreMerger(len(self._fvar.axes))
            if "STAT" in font:
                self._stat = font["STAT"]
            if "cvar" in font:
                self._cvar = font["cvar"]
        if self._avar is None and "avar" in font:
            self._avar = font["avar"]
        if self._mvar is None and "MVAR" in font:
            self._mvar = font["MVAR"]

        gvar_tag = "GVAR" if "GVAR" in font else "gvar"
        gvar_vars: dict[str, list[Any]] | None = None
        if gvar_tag in font:
            self._has_gvar = True
            gvar = font[gvar_tag]
            gvar.ensureDecompiled()
            gvar_vars = dict(gvar.variations)
            self._gvar_variations.update(gvar_vars)

        glyph_order = list(font.getGlyphOrder())
        self._hvar_entries.append((glyph_order, font.get("HVAR"), gvar_vars))
        self._vvar_entries.append((glyph_order, font.get("VVAR"), gvar_vars))

        # Remap GDEF.VarStore indices across all layout tables before Merger runs.
        assert self._gdef_store is not None
        if "GDEF" in font and getattr(font["GDEF"].table, "VarStore", None) is not None:
            vmap = self._gdef_store.add(font["GDEF"].table.VarStore)
            done: set[int] = set()
            for tag in _DEVICE_TABLES:
                if tag in font:
                    font[tag].table.remap_device_varidxes(vmap, done=done)
            font["GDEF"].table.VarStore = None

        # Run standard layout pre-merge (maps indices to live Lookup/Feature objects).
        super()._preMerge(font)

        # Record default feature lookups and detach FeatureVariations before Merger runs.
        for tag in ("GSUB", "GPOS"):
            if tag not in font:
                continue
            table = font[tag].table
            feature_list = getattr(table, "FeatureList", None)
            lookup_list = getattr(table, "LookupList", None)
            if feature_list:
                for fr in feature_list.FeatureRecord:
                    if fr and fr.Feature:
                        self._default_feature_lookups[tag].setdefault(
                            (font_idx, fr.FeatureTag), []
                        ).extend(fr.Feature.LookupListIndex)
            fv = getattr(table, "FeatureVariations", None)
            if fv is not None:
                if fv.FeatureVariationRecord and feature_list and lookup_list:
                    for rec in fv.FeatureVariationRecord:
                        subs: list[tuple[str, list[Any]]] = []
                        if rec.FeatureTableSubstitution:
                            for srec in rec.FeatureTableSubstitution.SubstitutionRecord:
                                feat_tag = feature_list.FeatureRecord[srec.FeatureIndex].FeatureTag
                                lookups = [
                                    lookup_list.Lookup[i] for i in srec.Feature.LookupListIndex
                                ]
                                subs.append((feat_tag, lookups))
                        self._fv_records[tag].append((font_idx, rec.ConditionSet, subs))
                table.FeatureVariations = None

    def _attach_fv_sentinels(self, mega: TTFont) -> None:
        """Keep FeatureVariations lookups alive across layoutPostMerge."""
        for tag in ("GSUB", "GPOS"):
            records = self._fv_records[tag]
            if not records or tag not in mega:
                continue
            table = mega[tag].table
            if not table.FeatureList or not table.ScriptList:
                continue
            langsys = _first_langsys(table.ScriptList)
            if langsys is None:
                continue
            fv_lookups: list[Any] = []
            seen: set[int] = set()
            for _, _, subs in records:
                for _, lookups in subs:
                    for lookup in lookups:
                        if id(lookup) not in seen:
                            seen.add(id(lookup))
                            fv_lookups.append(lookup)
            if not fv_lookups:
                continue
            sentinel_rec = ot.FeatureRecord()
            sentinel_rec.FeatureTag = _SENTINEL_FEATURE_TAG
            sentinel_feat = ot.Feature()
            sentinel_feat.FeatureParams = None
            sentinel_feat.LookupListIndex = list(fv_lookups)
            sentinel_feat.LookupCount = len(fv_lookups)
            sentinel_rec.Feature = sentinel_feat
            # Append at the very end so removing it afterwards leaves all other indices intact.
            table.FeatureList.FeatureRecord.append(sentinel_rec)
            table.FeatureList.FeatureCount = len(table.FeatureList.FeatureRecord)
            langsys.FeatureIndex.append(sentinel_rec)
            langsys.FeatureCount = len(langsys.FeatureIndex)
            self._sentinels[tag] = (sentinel_rec, langsys, fv_lookups)

    def _restore_feature_variations(self, mega: TTFont) -> None:
        for tag in ("GSUB", "GPOS"):
            records = self._fv_records[tag]
            if not records or tag not in mega:
                continue
            table = mega[tag].table
            lookup_to_idx: dict[int, int] = {}
            if tag in self._sentinels:
                sentinel_rec, _langsys, fv_lookups = self._sentinels[tag]
                mapped = sentinel_rec.Feature.LookupListIndex
                for obj, idx in zip(fv_lookups, mapped):
                    lookup_to_idx[id(obj)] = idx
                sentinel_idx = table.FeatureList.FeatureRecord.index(sentinel_rec)
                table.FeatureList.FeatureRecord.pop(sentinel_idx)
                table.FeatureList.FeatureCount = len(table.FeatureList.FeatureRecord)
                for sr in table.ScriptList.ScriptRecord:
                    langsyses = [
                        sr.Script.DefaultLangSys,
                        *(lsr.LangSys for lsr in sr.Script.LangSysRecord),
                    ]
                    for ls in langsyses:
                        if ls is None:
                            continue
                        ls.FeatureIndex = [
                            i - 1 if i > sentinel_idx else i
                            for i in ls.FeatureIndex
                            if i != sentinel_idx
                        ]
                        ls.FeatureCount = len(ls.FeatureIndex)
                        if ls.ReqFeatureIndex != 0xFFFF and ls.ReqFeatureIndex > sentinel_idx:
                            ls.ReqFeatureIndex -= 1

            # Map surviving Lookup objects (including default feature lookups) to final indices.
            if table.LookupList:
                for idx, obj in enumerate(table.LookupList.Lookup):
                    lookup_to_idx[id(obj)] = idx

            # Group FeatureVariationRecords by ConditionSet, preserving first-seen order.
            by_cond: dict[tuple, tuple[Any, dict[str, dict[int, list[Any]]]]] = {}
            for font_idx, cond_set, subs in records:
                ckey = _condition_set_key(cond_set)
                if ckey not in by_cond:
                    by_cond[ckey] = (cond_set, {})
                _, per_feat = by_cond[ckey]
                for feat_tag, lookups in subs:
                    per_feat.setdefault(feat_tag, {})[font_idx] = lookups

            # Surviving FeatureIndices per FeatureTag in the merged FeatureList.
            feat_indices_by_tag: dict[str, list[int]] = {}
            if table.FeatureList:
                for fidx, fr in enumerate(table.FeatureList.FeatureRecord):
                    feat_indices_by_tag.setdefault(fr.FeatureTag, []).append(fidx)

            fv_list = []
            for cond_set, per_feat in by_cond.values():
                sub_recs = []
                for feat_tag, font_subs in per_feat.items():
                    merged_indices: list[int] = []
                    seen_idx: set[int] = set()
                    for f_i in range(self._font_idx):
                        lookups = font_subs.get(
                            f_i, self._default_feature_lookups[tag].get((f_i, feat_tag), [])
                        )
                        for obj in lookups:
                            lidx = lookup_to_idx.get(id(obj))
                            if lidx is not None and lidx not in seen_idx:
                                seen_idx.add(lidx)
                                merged_indices.append(lidx)
                    for fidx in feat_indices_by_tag.get(feat_tag, []):
                        srec = ot.FeatureTableSubstitutionRecord()
                        srec.FeatureIndex = fidx
                        feat = ot.Feature()
                        feat.FeatureParams = None
                        feat.LookupListIndex = list(merged_indices)
                        feat.LookupCount = len(merged_indices)
                        srec.Feature = feat
                        sub_recs.append(srec)
                if sub_recs:
                    sub_recs.sort(key=lambda r: r.FeatureIndex)
                    fts = ot.FeatureTableSubstitution()
                    fts.Version = 0x00010000
                    fts.SubstitutionRecord = sub_recs
                    fts.SubstitutionCount = len(sub_recs)
                    fvr = ot.FeatureVariationRecord()
                    fvr.ConditionSet = cond_set
                    fvr.FeatureTableSubstitution = fts
                    fv_list.append(fvr)

            if fv_list:
                fv = ot.FeatureVariations()
                fv.Version = 0x00010000
                fv.FeatureVariationRecord = fv_list
                fv.FeatureVariationCount = len(fv_list)
                table.FeatureVariations = fv
                table.Version = max(table.Version, 0x00010001)

    def _postMerge(self, mega: TTFont) -> None:
        self._attach_fv_sentinels(mega)
        super()._postMerge(mega)
        self._restore_feature_variations(mega)

        if self._gdef_store and "GDEF" in mega:
            gd = mega["GDEF"].table
            gd.Version = max(gd.Version, 0x00010003)
            if not hasattr(gd, "MarkGlyphSetsDef"):
                gd.MarkGlyphSetsDef = None
            gd.VarStore = self._gdef_store.build()

        mega["fvar"] = self._fvar
        if self._avar is not None:
            mega["avar"] = self._avar
        if self._stat is not None:
            mega["STAT"] = self._stat
        if self._mvar is not None:
            mega["MVAR"] = self._mvar
        if self._cvar is not None and "cvt " in mega:
            mega["cvar"] = self._cvar

        if self._has_gvar:
            gvar_tag = "GVAR" if "GLYF" in mega else "gvar"
            gvar = newTable(gvar_tag)
            gvar.version = 1
            gvar.reserved = 0
            gvar.axisCount = len(self._fvar.axes)
            gvar.variations = self._gvar_variations
            mega[gvar_tag] = gvar

        axis_tags = [a.axisTag for a in self._fvar.axes]
        glyph_order = list(mega.getGlyphOrder())
        hvar = _merge_metrics_var("HVAR", self._hvar_entries, axis_tags, glyph_order)
        if hvar is not None:
            mega["HVAR"] = hvar
        vvar = _merge_metrics_var("VVAR", self._vvar_entries, axis_tags, glyph_order)
        if vvar is not None:
            mega["VVAR"] = vvar
