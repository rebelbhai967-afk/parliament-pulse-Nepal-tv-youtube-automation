"""Deterministic selection of official Parliament collections across Houses/sources."""


def select_balanced_collections(collections, max_collections):
    """Round-robin House/source buckets so fallback archives are not starved.

    Legacy collections are listed first by discovery and remain first within
    each bucket. Digital Parliament collections are retained as a reserve
    rather than being crowded out by a large legacy archive.
    """
    limit = max(0, int(max_collections))
    if limit == 0:
        return []

    buckets = {}
    seen = set()
    houses = []
    for item in collections:
        url = item.get("url")
        house = item.get("house", "")
        platform = item.get("platform") or "legacy_parliament"
        if not url or not house:
            continue
        key = (house, platform, url)
        if key in seen:
            continue
        seen.add(key)
        bucket_key = (house, platform)
        if house not in houses:
            houses.append(house)
        buckets.setdefault(bucket_key, []).append(item)

    platform_order = ("legacy_parliament", "digital_parliament")
    bucket_order = [
        (house, platform)
        for house in houses
        for platform in platform_order
        if buckets.get((house, platform))
    ]
    # Preserve any additional official platform labels after known source types.
    bucket_order.extend(
        key for key in buckets
        if key not in bucket_order
    )

    selected = []
    while len(selected) < limit:
        added = False
        for key in bucket_order:
            pool = buckets.get(key, [])
            if pool:
                selected.append(pool.pop(0))
                added = True
                if len(selected) >= limit:
                    break
        if not added:
            break
    return selected
