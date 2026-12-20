"""Context-aware preset suggestions for the chat quick chips.

The suggestions depend on the real project context collected for the active
layer (geometry type, CRS, selection, other layers and rasters) instead of
offering the same fixed chips to every user.
"""

GEOGRAPHIC_CRS = {
    "EPSG:4326",
    "EPSG:4269",
    "EPSG:4258",
    "EPSG:4612",
    "CRS:84",
    "OGC:CRS84",
}

GENERIC_PRESETS = ("buffer", "dissolve", "zonal", "filter", "areas", "reproject")


def _is_geographic(crs):
    value = str(crs or "").strip().upper()
    if value in GEOGRAPHIC_CRS:
        return True
    if value.startswith("EPSG:"):
        try:
            code = int(value.split(":", 1)[1])
        except ValueError:
            return False
        # EPSG 4000-4999 are geographic 2D CRSs.
        return 4000 <= code < 5000
    return False


def _geometry(layer):
    return str((layer or {}).get("geometry") or "").strip().lower()


def _has_raster(context):
    for layer in context.get("layers") or []:
        kind = str(layer.get("type") or "").lower()
        if "raster" in kind:
            return True
    return False


def _active_layer(context):
    name = context.get("active_layer")
    if not name:
        return None
    for layer in context.get("layers") or []:
        if layer.get("name") == name:
            return layer
    return {"name": name}


def suggest_presets(context, limit=5):
    """Return an ordered list of preset keys (subset of ``GENERIC_PRESETS``).

    Returns an empty list when there is no active layer: the dock shows a
    small hint instead of irrelevant chips.
    """
    context = context or {}
    active = _active_layer(context)
    if active is None:
        return []
    geometry = _geometry(active)
    geographic = _is_geographic(context.get("crs") or active.get("crs"))
    raster = _has_raster(context)
    selection = active.get("selected") or 0
    try:
        selection = int(selection)
    except (TypeError, ValueError):
        selection = 0

    keys = []
    if geometry == "polígono":
        keys = ["buffer", "dissolve", "areas"]
        if raster:
            keys.append("zonal")
        if geographic:
            keys.append("reproject")
        keys.append("filter")
    elif geometry == "línea":
        keys = ["buffer", "dissolve"]
        keys.append("reproject" if geographic else "areas")
        keys.append("filter")
    elif geometry == "punto":
        keys = ["buffer", "filter"]
        if geographic:
            keys.append("reproject")
        keys.append("areas")
    else:
        keys = ["filter", "reproject"]

    if selection > 0 and "filter" in keys:
        keys.remove("filter")
        keys.insert(1, "filter")
    if raster and "zonal" not in keys:
        keys.insert(1, "zonal")
    if not geographic and "reproject" in keys and geometry != "polígono":
        # Reprojection is still useful for non-metric CRS; keep it last.
        keys.remove("reproject")
        keys.append("reproject")
    return [key for key in keys if key in GENERIC_PRESETS][:limit]
