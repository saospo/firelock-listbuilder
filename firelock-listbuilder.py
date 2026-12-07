#!/usr/bin/env python3
"""
Firelock 198X - offline army bag builder for Tabletop Simulator.

Reads an army list and the cached Firelock 198X mod, and writes a TTS Saved
Object: one bag holding every listed unit, already flipped to its blind state
(state 2) and renamed to its pseudonym. Fixed-wing aircraft (no blind state)
go in revealed. In TTS: Objects -> Saved Objects -> click the bag to spawn it.

Nothing printed by this script says which unit sits under which blind, so a
second player at the same computer can run it without spoiling their list.

    python3 firelock-listbuilder.py list.csv --name "Army A"
    python3 firelock-listbuilder.py --name "Army B"        # paste list, then Ctrl-D
    python3 firelock-listbuilder.py --name "Try and Cross This Hackensack" --classic --aliases some-schema.json

LIST FORMAT - CSV, tab-separated (pasted from a spreadsheet), or JSON:

    # faction: Federal States-Army       <- optional; otherwise inferred
    # classic                            <- optional: use "(Classic)" bags. alternatively, call using --classic flag
    # no assets                          <- optional: skip dice/tokens/cards
    Unit,Pseudonym,Points,Notes          <- optional header; extra columns ignored
    "Type 71 ""Tusker-K"" MBT",Hammer 1,50,
    Reservists,Lima 1

    {"faction": "...", "units": [{"name": "...", "pseudonym": "..."}]}

ALIASES (default is ./aliases.json --aliases file.json): one-to-many, flipped on load.

    {"Type 71 \\"Tusker-K\\" MBT": ["alias one", "alias two"]}
"""

import argparse
import copy
import csv
import io
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = SCRIPT_DIR / "settings.json"
DEFAULT_ALIASES = SCRIPT_DIR / "aliases.json"
MOD_ID = "2951363920"
OS_KEY = {"win32": "windows", "darwin": "mac"}.get(sys.platform, "linux")

UNIT_BAG = re.compile(r"^(.*?) Units$")
CLASSIC_BAG = re.compile(r"^(.*?) Units \(Classic\)$")
UNIT_NAME = re.compile(r"^(.*?)\s*\[([^\]]*)\]\s*\[([^\]]*)\]\s*$")  # Name [Faction] [Cost]
BLIND_STATE = "2"
BLIND_MARKER = "Unidentified"  # state 2 is a blind only if named like this

NAME_HEADERS = ("unit", "name", "nickname")
PSEUDONYM_HEADERS = ("pseudonym", "blind", "alias", "callsign", "codename")


class ListError(Exception):
    pass


def load_paths(using_default_mod: bool=True):
    """Returns (mod_file, saved_objects_dir) for this OS, from settings.json."""
    try:
        s = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))[OS_KEY]
        tts = Path(s["tts_folder"]).expanduser()
        mods = tts / Path(s["mod_folder"]).expanduser()
        saves = tts / Path(s["saved_objects"]).expanduser()
    except FileNotFoundError:
        raise ListError(f"Missing {SETTINGS_FILE}. Re-download it alongside the script.")
    except KeyError as e:
        raise ListError(f'{SETTINGS_FILE}: missing {e} under "{OS_KEY}".')

    where = f'in {SETTINGS_FILE}, under "{OS_KEY}"'
    if using_default_mod and not mods.is_dir():
        raise ListError(f"Mod folder not found: {mods}\nFix \"mod_folder\" or \"tts_folder\" {where}.")
    if not saves.is_dir():
        raise ListError(f"Saved Objects folder not found: {saves}\nFix \"saved_objects\" or \"tts_folder\" {where}.")

    mod_file = mods / f"{MOD_ID}.json"
    if using_default_mod and not mod_file.is_file():
        raise ListError(f"Firelock mod not found at {mod_file}\n"
                        "Subscribe to it on the Steam Workshop and load it in TTS once, then try again.")
    return mod_file, saves


def normalize(s):
    s = re.sub(r"[\"'“”‘’]", "", s.lower())
    return " ".join(re.sub(r"[^0-9a-z]+", " ", s).split())


def parse_cost(cost):
    m = re.search(r"(\d+)\s*pts", cost or "")
    return int(m.group(1)) if m else 0


# --------------------------------------------------------------------------
# Input
# --------------------------------------------------------------------------

def parse_input(text):
    """Returns {faction, classic, assets, rows: [{name, pseudonym, source}]}."""
    spec = {"faction": None, "classic": False, "assets": True, "rows": []}

    if text.lstrip()[:1] in ("{", "["):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise ListError(f"Input looks like JSON but couldn't be parsed: {e}")
        units = data.get("units", []) if isinstance(data, dict) else data
        if isinstance(data, dict):
            spec["faction"] = data.get("faction")
            spec["classic"] = data.get("classic") is True
            spec["assets"] = data.get("assets") is not False
        for i, u in enumerate(units, 1):
            if not isinstance(u, dict):
                continue
            name = u.get("name") or u.get("unit") or u.get("nickname")
            pseudo = u.get("pseudonym") or u.get("blind") or u.get("alias") or u.get("callsign")
            if name and str(name).strip():
                spec["rows"].append({"name": str(name).strip(),
                                     "pseudonym": str(pseudo or "").strip(),
                                     "source": f"units[{i}]"})
        return spec

    delim = "\t" if "\t" in text else ","
    name_col, pseudo_col, header_checked = 0, 1, False
    spec["table"] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            directive = stripped[1:].strip()
            m = re.match(r"(?i)faction\s*:\s*(.+)$", directive)
            if m:
                spec["faction"] = m.group(1).strip()
            elif normalize(directive) == "classic":
                spec["classic"] = True
            elif normalize(directive) == "no assets":
                spec["assets"] = False
            continue
        cells = [c.strip() for c in next(csv.reader(io.StringIO(stripped), delimiter=delim))]
        spec["table"].append((line_no, cells))
        if not header_checked:
            header_checked = True  # only the first data-looking row may be a header
            h_name = _header_index(cells, NAME_HEADERS)
            h_pseudo = _header_index(cells, PSEUDONYM_HEADERS)
            if h_name is not None or h_pseudo is not None:
                name_col = h_name if h_name is not None else name_col
                pseudo_col = h_pseudo if h_pseudo is not None else pseudo_col
                continue
        name = cells[name_col] if name_col < len(cells) else ""
        if name:
            pseudo = cells[pseudo_col] if pseudo_col < len(cells) else ""
            spec["rows"].append({"name": name, "pseudonym": pseudo, "source": f"line {line_no}"})
    return spec


def _header_index(cells, aliases):
    for i, cell in enumerate(cells):
        c = normalize(cell)
        if any(c == a or a in c for a in aliases):
            return i
    return None


def load_aliases(path):
    """Flips {canonical: [alias, ...]} into {normalized alias: canonical}."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    lookup, clashes = {}, []
    for canonical, aliases in data.items():
        for alias in [*aliases, canonical]:
            key = normalize(alias)
            if key in lookup and lookup[key] != canonical:
                clashes.append(f"alias '{alias}' maps to both '{lookup[key]}' and '{canonical}'")
            lookup[key] = canonical
    if clashes:
        raise ListError("Alias clashes:\n  " + "\n  ".join(clashes))
    return lookup


def table_to_rows(table, is_unit):
    """Treats the first row as headers only if it has a header keyword AND its
    first cell isn't a unit. Returns (rows, header_line or None)."""
    name_col, pseudo_col, header_line = 0, 1, None
    if table:
        line_no, cells = table[0]
        h_pseudo = _header_index(cells, PSEUDONYM_HEADERS)
        h_name = _header_index(cells, NAME_HEADERS)
        if (h_name is not None or h_pseudo is not None) and not is_unit(cells[0]):
            name_col = h_name if h_name is not None else 0
            pseudo_col = h_pseudo if h_pseudo is not None else 1
            header_line, table = line_no, table[1:]
    rows = []
    for line_no, cells in table:
        name = cells[name_col] if name_col < len(cells) else ""
        if name:
            pseudo = cells[pseudo_col] if pseudo_col < len(cells) else ""
            rows.append({"name": name, "pseudonym": pseudo, "source": f"line {line_no}"})
    return rows, header_line


# --------------------------------------------------------------------------
# Catalog (from the cached mod)
# --------------------------------------------------------------------------

def has_blind(data):
    blind = (data.get("States") or {}).get(BLIND_STATE)
    return bool(blind) and BLIND_MARKER in (blind.get("Nickname") or "")


def build_catalog(mod, classic):
    pattern = CLASSIC_BAG if classic else UNIT_BAG
    factions = {}
    for bag in mod["ObjectStates"]:
        m = pattern.match(bag.get("Nickname") or "") if bag.get("Name") == "Bag" else None
        if not m:
            continue
        faction = m.group(1)
        units, assets = [], []
        for child in bag.get("ContainedObjects", []):
            nick = child.get("Nickname") or ""
            um = UNIT_NAME.match(nick)
            if um and um.group(2) == faction:
                norm = normalize(um.group(1))
                units.append({"name": um.group(1), "cost": parse_cost(um.group(3)),
                              "norm": norm, "words": set(norm.split()),
                              "blind": has_blind(child), "data": child})
            elif child.get("Name") == "Bag" and "Assets" in nick:
                assets.extend(child.get("ContainedObjects", []))
            elif not um and child.get("Name") != "Bag":
                assets.append(child)  # classic bags keep tokens/cards loose
        factions[faction] = {"units": units, "assets": assets}
    return factions


def match_unit(query, units):
    """Exact normalized match, else the unique unit containing every query word
    with the fewest extra words. Returns (unit, ties)."""
    q = normalize(query)
    if not q:
        return None, []
    qwords = q.split()
    best, ties = None, []
    for u in units:
        if u["norm"] == q:
            return u, []
        if all(w in u["words"] for w in qwords):
            extra = len(u["words"]) - len(qwords)
            if best is None or extra < best:
                best, ties = extra, [u]
            elif extra == best:
                ties.append(u)
    if len(ties) == 1:
        return ties[0], []
    return None, [u["name"] for u in ties]


def resolve_faction(name, factions):
    q = normalize(name)
    for f in factions:
        nf = normalize(f)
        if nf == q or (len(q) >= 4 and q in nf):
            return f
    return None


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------

def to_blind(unit_data, pseudonym):
    """In TTS save data the active state is the top level and inactive ones sit
    in States keyed by id; flipping promotes States["2"] and files the revealed
    unit under States["1"]."""
    revealed = copy.deepcopy(unit_data)
    others = revealed.pop("States")
    blind = copy.deepcopy(others[BLIND_STATE])
    blind["Nickname"] = pseudonym
    blind["Transform"] = revealed["Transform"]
    blind["States"] = {"1": revealed, **{k: v for k, v in others.items() if k != BLIND_STATE}}
    return blind


def strip_guids(data):
    data.pop("GUID", None)
    for child in data.get("ContainedObjects", []):
        strip_guids(child)
    for state in (data.get("States") or {}).values():
        strip_guids(state)
    return data


def build(spec, mod, aliases):
    """Returns (bag_object_data, problems, summary). Problems only echo the
    author's own input; nothing reveals pseudonym -> unit."""
    factions = build_catalog(mod, spec["classic"])
    if not factions:
        raise ListError("No faction unit bags found in the mod file.")

    header_line = None
    if "table" in spec:
        all_units = [u for f in factions.values() for u in f["units"]]

        def is_unit(s):
            q = aliases.get(normalize(s), s) if aliases else s
            unit, ties = match_unit(q, all_units)
            return bool(unit or ties)

        spec["rows"], header_line = table_to_rows(spec["table"], is_unit)

    rows = spec["rows"]
    if aliases:
        rows = [{**r, "name": aliases.get(normalize(r["name"]), r["name"])} for r in rows]

    faction = resolve_faction(spec["faction"], factions) if spec["faction"] else None
    problems = []
    if spec["faction"] and not faction:
        problems.append(f"unknown faction '{spec['faction']}', guessing from units")
    if not faction:
        hits = {f: sum(1 for r in rows if match_unit(r["name"], v["units"])[0]) for f, v in factions.items()}
        faction = max(hits, key=hits.get) if hits and max(hits.values()) > 0 else None
    if not faction:
        raise ListError("Couldn't match any units to a faction.")

    contents, seen, total, blinds, revealed = [], set(), 0, 0, 0
    for r in rows:
        unit, ties = match_unit(r["name"], factions[faction]["units"])
        if not unit:
            if ties:
                problems.append(f"{r['source']}: '{r['name']}' is ambiguous: " + " | ".join(ties))
            else:
                problems.append(f"{r['source']}: '{r['name']}' not found in {faction}")
            continue
        pseudo = r["pseudonym"]
        if unit["blind"]:
            if not pseudo:
                problems.append(f"{r['source']}: '{r['name']}' has no pseudonym")
                continue
            if normalize(pseudo) in seen:
                problems.append(f"{r['source']}: pseudonym '{pseudo}' used more than once")
            seen.add(normalize(pseudo))
            obj = to_blind(unit["data"], pseudo)
            blinds += 1
        else:
            obj = copy.deepcopy(unit["data"])  # fixed-wing aircraft: no blind state
            revealed += 1
        contents.append(strip_guids(obj))
        total += unit["cost"]

    if spec["assets"]:
        contents.extend(strip_guids(copy.deepcopy(a)) for a in factions[faction]["assets"])

    bag = {
        "Name": "Bag",
        "Transform": {"posX": 0, "posY": 2, "posZ": 0, "rotX": 0, "rotY": 0, "rotZ": 0,
                      "scaleX": 1, "scaleY": 1, "scaleZ": 1},
        "Nickname": "", "Description": "", "GMNotes": "",
        "ColorDiffuse": {"r": 0.7, "g": 0.7, "b": 0.7},
        "Locked": False, "Grid": True, "Snap": True, "Autoraise": True, "Sticky": True,
        "Tooltip": True, "GridProjection": False, "Hands": False,
        "ContainedObjects": contents,
    }
    summary = f"{faction}: {blinds} blind(s), {revealed} revealed aircraft, {total} pts"

    if header_line:
        summary += f" (line {header_line} read as column headers)"

    return bag, problems, summary


def saved_object(bag, name):
    bag["Nickname"] = name
    return {"SaveName": name, "Date": "", "VersionNumber": "", "GameMode": "", "GameType": "",
            "GameComplexity": "", "Tags": [], "Gravity": 0.5, "PlayArea": 0.5, "Table": "",
            "Sky": "", "Note": "", "TabStates": {}, "LuaScript": "", "LuaScriptState": "",
            "XmlUI": "", "ObjectStates": [bag]}


def main():
    ap = argparse.ArgumentParser(description="Build a Firelock 198X army bag of blinds as a TTS Saved Object.")
    ap.add_argument("list", nargs="?", help="army list file (CSV/TSV/JSON); omit to paste on stdin")
    ap.add_argument("--name", required=True, help="bag name, also the Saved Object's name")
    ap.add_argument("--mod", default=None, type=Path, help="Firelock mod JSON (default: from settings.json)")
    ap.add_argument("--aliases", type=Path, default=DEFAULT_ALIASES, help="alias JSON: {canonical unit name: [aliases...]}")
    ap.add_argument("--out", type=Path, help="output file (default: Saved Objects folder from settings.json)")
    ap.add_argument("--stdout", action="store_true", help="print the JSON instead of writing a file")
    ap.add_argument("--force", action="store_true", help="overwrite an existing output file")
    ap.add_argument("--strict", action="store_true", help="refuse to write if any line has a problem")
    ap.add_argument("--classic", action="store_true", help="use classic standees as opposed to more resource intensive new ones")
    args = ap.parse_args()

    try:
        if args.list:
            text = Path(args.list).read_text(encoding="utf-8-sig")
        else:
            eof = "Ctrl-Z then Enter" if sys.platform == "win32" else "Ctrl-D"
            print(f"Paste the list, then {eof} on a new line:", file=sys.stderr)
            text = sys.stdin.read()

        using_default_mod = args.mod is None
        mod_file, saves_dir = load_paths(using_default_mod)
        mod = json.loads((args.mod or mod_file).read_text(encoding="utf-8"))
        safe_name = re.sub(r'[\\/:*?"<>|]', "_", args.name)
        out = args.out or saves_dir / f"{safe_name}.json"
        aliases = load_aliases(args.aliases) if args.aliases.exists() else None

        spec = parse_input(text)
        if args.classic:
            spec["classic"] = True

        bag, problems, summary = build(spec, mod, aliases)
    except (ListError, OSError, json.JSONDecodeError) as e:
        sys.exit(f"error: {e}")

    for p in problems:
        print(f"warning: {p}", file=sys.stderr)
    if problems and args.strict:
        sys.exit("Nothing written (--strict).")

    out_json = json.dumps(saved_object(bag, args.name), indent=2)
    if args.stdout:
        print(out_json)
    else:
        if out.exists() and not args.force:
            sys.exit(f"error: {out} already exists (use --force to overwrite)")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(out_json, encoding="utf-8")
        print(f"Wrote {out}", file=sys.stderr)
    print(summary, file=sys.stderr)


if __name__ == "__main__":
    main()
