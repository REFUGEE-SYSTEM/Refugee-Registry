"""Uganda region & settlement lookup and validation matching ref_settlement_location."""

from __future__ import annotations

import logging
import re

from .domain_validation_utils import validation_error

_logger = logging.getLogger("g2p-register-domain-service")

VALID_REGION_CODES = {"CENTRAL", "EASTERN", "NORTHERN", "WESTERN"}

_SETTLEMENTS = {
    "NAKIVALE": "WESTERN",
    "BIDI_BIDI": "NORTHERN",
    "RHINO_CAMP": "NORTHERN",
}

_DISTRICTS_BY_REGION = {
    "CENTRAL": [
        "Kalangala", "Kampala", "Kiboga", "Luwero", "Masaka", "Mpigi", "Mubende",
        "Mukono", "Nakasongola", "Rakai", "Ssembabule", "Kayunga", "Wakiso",
        "Lwengo", "Mityana", "Nakaseke", "Buikwe", "Bukomansimbi", "Butambala",
        "Buvuma", "Gomba", "Kalungu", "Kyankwanzi", "Lyantonde", "Kyotera",
        "Kassanda", "Masaka City",
    ],
    "EASTERN": [
        "Amuria", "Katakwi", "Soroti", "Soroti City", "Kumi", "Ngora", "Bukedea",
        "Bulambuli", "Kween", "Kapchorwa", "Bukwo", "Sironko", "Mbale City",
        "Mbale", "Bududa", "Manafwa", "Namisindwa", "Tororo", "Busia",
        "Butaleja", "Budaka", "Pallisa", "Kibuku", "Butebo", "Kaliro",
        "Namutumba", "Iganga", "Bugweri", "Jinja", "Jinja City", "Mayuge",
        "Namayingo", "Bugiri", "Luuka", "Kamuli", "Buyende", "Serere",
        "Kaberamaido", "Kalaki", "Amolatar", "Kwania",
    ],
    "NORTHERN": [
        "Koboko", "Yumbe", "Moyo", "Obongi", "Maracha", "Terego", "Arua City",
        "Arua", "Madi-Okollo", "Zombo", "Nebbi", "Pakwach", "Adjumani", "Amuru",
        "Gulu", "Gulu City", "Nwoya", "Omoro", "Oyam", "Lira", "Lira City",
        "Kole", "Dokolo", "Otuke", "Pader", "Agago", "Kitgum", "Lamwo",
        "Karenga", "Kaabong", "Kotido", "Abim", "Moroto", "Napak", "Alebtong",
        "Kapelebyong", "Amudat", "Nabilatuk", "Nakapiripirit",
    ],
    "WESTERN": [
        "Bundibugyo", "Ntoroko", "Buliisa", "Hoima", "Hoima City", "Kikuube",
        "Kagadi", "Kakumiro", "Kibaale", "Kyenjojo", "Kyegegwa", "Kamwenge",
        "Fort Portal City", "Kabarole", "Bunyangabu", "Kasese", "Kitagwenda",
        "Ibanda", "Rubirizi", "Buhweju", "Bushenyi", "Mitooma", "Kanungu",
        "Rukungiri", "Rukiga", "Kabale", "Kisoro", "Rubanda", "Ntungamo",
        "Rwampara", "Sheema", "Mbarara", "Mbarara City", "Isingiro", "Kiruhura",
        "Kazo", "Masindi", "Kiryandongo", "Apac",
    ],
}

SETTLEMENT_TO_REGION: dict[str, str] = dict(_SETTLEMENTS)
for _reg, _dists in _DISTRICTS_BY_REGION.items():
    for _d in _dists:
        _code = re.sub(r"[^A-Z0-9]+", "_", _d.strip().upper()).strip("_")
        SETTLEMENT_TO_REGION[_code] = _reg


def validate_and_normalize_location(
    record: dict, *, strict: bool = True, submission_id: str | None = None
) -> None:
    """Validate and normalize current_region and current_settlement.

    - If current_settlement is set without current_region, auto-fills current_region.
    - If both are set and mismatch, raises validation_error when strict=True, or logs
      a warning with submission_id when strict=False (ingest path).
    """
    raw_reg = record.get("current_region")
    raw_set = record.get("current_settlement")
    reg = str(raw_reg).strip().upper() if raw_reg is not None and str(raw_reg).strip() else None
    settlement = (
        str(raw_set).strip().upper() if raw_set is not None and str(raw_set).strip() else None
    )

    if reg is not None and reg not in VALID_REGION_CODES:
        if strict:
            validation_error(f"current_region must be one of {sorted(VALID_REGION_CODES)}")
        _logger.warning("Invalid current_region %r on submission %s", reg, submission_id)
        return

    if settlement is not None:
        expected_reg = SETTLEMENT_TO_REGION.get(settlement)
        if expected_reg is None:
            if strict:
                validation_error(f"Unknown current_settlement: {settlement}")
            _logger.warning("Unknown current_settlement %r on submission %s", settlement, submission_id)
            return
        if reg is None:
            reg = expected_reg
        elif reg != expected_reg:
            if strict:
                validation_error("Settlement does not belong to the selected region")
            _logger.warning(
                "Location mismatch on submission %s: settlement=%s expects region=%s, got=%s",
                submission_id,
                settlement,
                expected_reg,
                reg,
            )

    if "current_region" in record or reg is not None:
        record["current_region"] = reg
    if "current_settlement" in record or settlement is not None:
        record["current_settlement"] = settlement
