#!/usr/bin/env python3
"""Canonical Uganda Regions, Districts (146), and Refugee Settlements (3 -> 4 rows)."""

from __future__ import annotations

import re

REGIONS = [
    ("CENTRAL", "Central"),
    ("EASTERN", "Eastern"),
    ("NORTHERN", "Northern"),
    ("WESTERN", "Western"),
]

SETTLEMENTS = [
    ("NAKIVALE", "Nakivale", "SETTLEMENT", "Isingiro", "Western"),
    ("BIDI_BIDI", "Bidi Bidi", "SETTLEMENT", "Yumbe", "Northern"),
    ("RHINO_CAMP", "Rhino Camp", "SETTLEMENT", "Madi-Okollo", "Northern"),
    ("RHINO_CAMP", "Rhino Camp", "SETTLEMENT", "Terego", "Northern"),
]

DISTRICTS_BY_REGION = {
    "Central": [
        "Kalangala", "Kampala", "Kiboga", "Luwero", "Masaka", "Mpigi", "Mubende",
        "Mukono", "Nakasongola", "Rakai", "Ssembabule", "Kayunga", "Wakiso",
        "Lwengo", "Mityana", "Nakaseke", "Buikwe", "Bukomansimbi", "Butambala",
        "Buvuma", "Gomba", "Kalungu", "Kyankwanzi", "Lyantonde", "Kyotera",
        "Kassanda", "Masaka City",
    ],
    "Eastern": [
        "Amuria", "Katakwi", "Soroti", "Soroti City", "Kumi", "Ngora", "Bukedea",
        "Bulambuli", "Kween", "Kapchorwa", "Bukwo", "Sironko", "Mbale City",
        "Mbale", "Bududa", "Manafwa", "Namisindwa", "Tororo", "Busia",
        "Butaleja", "Budaka", "Pallisa", "Kibuku", "Butebo", "Kaliro",
        "Namutumba", "Iganga", "Bugweri", "Jinja", "Jinja City", "Mayuge",
        "Namayingo", "Bugiri", "Luuka", "Kamuli", "Buyende", "Serere",
        "Kaberamaido", "Kalaki", "Amolatar", "Kwania",
    ],
    "Northern": [
        "Koboko", "Yumbe", "Moyo", "Obongi", "Maracha", "Terego", "Arua City",
        "Arua", "Madi-Okollo", "Zombo", "Nebbi", "Pakwach", "Adjumani", "Amuru",
        "Gulu", "Gulu City", "Nwoya", "Omoro", "Oyam", "Lira", "Lira City",
        "Kole", "Dokolo", "Otuke", "Pader", "Agago", "Kitgum", "Lamwo",
        "Karenga", "Kaabong", "Kotido", "Abim", "Moroto", "Napak", "Alebtong",
        "Kapelebyong", "Amudat", "Nabilatuk", "Nakapiripirit",
    ],
    "Western": [
        "Bundibugyo", "Ntoroko", "Buliisa", "Hoima", "Hoima City", "Kikuube",
        "Kagadi", "Kakumiro", "Kibaale", "Kyenjojo", "Kyegegwa", "Kamwenge",
        "Fort Portal City", "Kabarole", "Bunyangabu", "Kasese", "Kitagwenda",
        "Ibanda", "Rubirizi", "Buhweju", "Bushenyi", "Mitooma", "Kanungu",
        "Rukungiri", "Rukiga", "Kabale", "Kisoro", "Rubanda", "Ntungamo",
        "Rwampara", "Sheema", "Mbarara", "Mbarara City", "Isingiro", "Kiruhura",
        "Kazo", "Masindi", "Kiryandongo", "Apac",
    ],
}


def slug_code(label: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", label.strip().upper()).strip("_")


def build_location_rows() -> list[tuple[str, str, str, str, str]]:
    rows = list(SETTLEMENTS)
    for region, districts in DISTRICTS_BY_REGION.items():
        for d in districts:
            rows.append((slug_code(d), d, "DISTRICT", d, region))
    return rows


def build_unique_settlement_options() -> list[tuple[str, str, str, str]]:
    """Return 149 unique (option_code, option_label, option_type, region) ordered by region."""
    seen: set[str] = set()
    opts: list[tuple[str, str, str, str]] = []
    # Put settlements first within their region or sorted cleanly per region
    by_region: dict[str, list[tuple[str, str, str, str]]] = {r: [] for _, r in REGIONS}
    for code, label, otype, _dist, region in build_location_rows():
        if code in seen:
            continue
        seen.add(code)
        by_region[region].append((code, label, otype, region))
    for _, region in REGIONS:
        # Settlements first, then alphabetical districts
        items = sorted(by_region[region], key=lambda x: (0 if x[2] == "SETTLEMENT" else 1, x[1]))
        opts.extend(items)
    return opts


if __name__ == "__main__":
    rows = build_location_rows()
    opts = build_unique_settlement_options()
    by_reg = {r: sum(1 for o in opts if o[3] == r) for _, r in REGIONS}
    code_regions: dict[str, set[str]] = {}
    for code, _lbl, _t, _d, reg in rows:
        code_regions.setdefault(code, set()).add(reg)
    multi = {k: v for k, v in code_regions.items() if len(v) > 1}
    print(f"Total ref_settlement_location rows: {len(rows)}")
    print(f"Total unique options: {len(opts)} -> by region: {by_reg}")
    print(f"Duplicate labels: {len(opts) - len({o[1] for o in opts})}")
    print(f"Multi-region codes: {multi}")
    assert len(rows) == 150
    assert len(opts) == 149
    assert by_reg == {"Central": 27, "Eastern": 41, "Northern": 41, "Western": 40}
    assert not multi
