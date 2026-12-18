"""Create a private profile or inspect the effective settings, entirely offline."""
import argparse
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1] / "config"
PROFILE = Path("user/profile.yaml")
LANGUAGES = ("en", "zh-CN", "ja")


def read(path):
    result = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    if not isinstance(result, dict):
        raise ValueError(f"Expected a mapping in {path}")
    return result


def load(folder=ROOT):
    base = folder / "defaults"
    if not base.is_dir():
        base = folder
    result = {k: read(base / f"{k}.yaml") for k in ("venues", "preferences", "sources")}
    path = folder / PROFILE
    user = read(path) if path.exists() else {}
    unknown = user.keys() - {"language", "weekday_start", "months", "venues", "priorities"}
    if unknown:
        raise ValueError(f"Unknown profile keys: {sorted(unknown)}")
    prefs = result["preferences"]
    lang = user.get("language", prefs["display"]["language"])
    start = user.get("weekday_start", prefs["time_filter"]["weekday_start_inclusive"])
    months = user.get("months", prefs["window"]["calendar_months"])
    if lang not in LANGUAGES:
        raise ValueError("Choose en, zh-CN or ja")
    if not isinstance(start, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", start):
        raise ValueError('Use a quoted 24-hour start time, e.g. "18:00"')
    if type(months) is not int or not 1 <= months <= 12:
        raise ValueError("Choose 1 to 12 calendar months")
    prefs["display"]["language"] = lang
    prefs["time_filter"]["weekday_start_inclusive"] = start
    prefs["window"]["calendar_months"] = months
    venues = result["venues"]["venues"]
    indexed = {v["venue_id"]: v for v in venues}
    ids = user.get("venues", list(indexed))
    if not isinstance(ids, list) or not ids or any(not isinstance(i, str) or i not in indexed for i in ids):
        raise ValueError("Choose at least one listed venue ID")
    if len(set(ids)) != len(ids) or len(indexed) != len(venues):
        raise ValueError("Duplicate venue ID")
    priorities = user.get("priorities", {})
    if not isinstance(priorities, dict):
        raise ValueError("Priorities must map venue IDs to P0, P1 or P2")
    for key, value in priorities.items():
        if key not in indexed or value not in ("P0", "P1", "P2"):
            raise ValueError(f"Invalid venue or priority: {key}")
        indexed[key]["priority"] = value
    result["venues"]["venues"] = [indexed[key] for key in ids]
    for position, venue in enumerate(result["venues"]["venues"], 1):
        venue["display_order"] = position
    return result


def initialize(folder, language):
    path = folder / PROFILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(f'language: {language}\nweekday_start: "18:00"\nmonths: 3\n'
                     '# venues: [suntory, triphony]\n# priorities: {triphony: P0}\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", choices=LANGUAGES, help="Create a new profile without overwriting one")
    args = parser.parse_args()
    if args.init:
        if (ROOT / PROFILE).exists():
            parser.error("Profile already exists. Edit config/user/profile.yaml to change settings.")
        initialize(ROOT, args.init)
    print(yaml.safe_dump(load(), allow_unicode=True, sort_keys=False))


if __name__ == "__main__":
    main()
