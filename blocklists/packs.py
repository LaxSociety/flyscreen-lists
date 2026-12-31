"""Checks country packs against packs/schema.json, plus a few rules a schema cannot say.

The small schema reader below understands only the words our schema uses, and
refuses any it does not know, so the schema file stays the single source of truth.
"""

import json
import re
from datetime import date
from pathlib import Path

from . import StopRelease

TYPES = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool}
KNOWN = {
    "$schema", "$defs", "$ref", "title", "description", "type", "const", "enum", "pattern",
    "minLength", "maxLength", "minimum", "maximum", "minItems", "uniqueItems", "items",
    "required", "properties", "additionalProperties",
}  # fmt: skip
NEVER_TOUCH = {"IN": ("140", "1600", "1601")}


def problems(value, schema, root, where="pack"):
    """Yield a plain sentence for everything that does not fit the schema."""
    unknown = set(schema) - KNOWN
    if unknown:
        raise ValueError(f"the schema uses words this checker does not know: {sorted(unknown)}")
    if "$ref" in schema:
        name = schema["$ref"].removeprefix("#/$defs/")
        yield from problems(value, root["$defs"][name], root, where)
    if "type" in schema:
        kind = TYPES[schema["type"]]
        if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
            yield f"{where} should be: {schema['type']}"
            return
    if "const" in schema and value != schema["const"]:
        yield f"{where} should be {schema['const']!r}"
    if "enum" in schema and value not in schema["enum"]:
        yield f"{where} should be one of {', '.join(schema['enum'])}, not {value!r}"
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", len(value)):
            yield f"{where} is too short or too long"
        if "pattern" in schema and not re.search(schema["pattern"], value):
            yield f"{where} has the wrong form: {value!r}"
    elif isinstance(value, int) and not isinstance(value, bool):
        if value < schema.get("minimum", value) or value > schema.get("maximum", value):
            yield f"{where} is out of range: {value}"
    elif isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            yield f"{where} needs at least {schema['minItems']}"
        if schema.get("uniqueItems") and len({json.dumps(item) for item in value}) < len(value):
            yield f"{where} has repeats"
        for number, item in enumerate(value):
            yield from problems(item, schema.get("items", {}), root, f"{where}[{number}]")
    elif isinstance(value, dict):
        known = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                yield f"{where} is missing {key}"
        for key, item in value.items():
            if key in known:
                yield from problems(item, known[key], root, f"{where}.{key}")
            elif schema.get("additionalProperties") is False:
                yield f"{where} has an unknown field: {key}"


def sender_matches(rule, sender):
    sender, value = sender.casefold(), rule["value"].casefold()
    return {
        "equals": sender == value,
        "starts_with": sender.startswith(value),
        "ends_with": sender.endswith(value),
    }[rule["match"]]


def sense_problems(pack, file_name):
    """Checks that need more than the shape of the file."""
    if file_name != pack["country"].lower() + ".json":
        yield f"the file should be called {pack['country'].lower()}.json"
    for what in [("pack", pack["updated"])] + [(s["id"], s["read_on"]) for s in pack["sources"]]:
        try:
            date.fromisoformat(what[1])
        except ValueError:
            yield f"{what[0]}: {what[1]} is not a real date"
    rules = pack["sender_rules"] + pack["number_rules"]
    known = [source["id"] for source in pack["sources"]]
    ids = [rule["id"] for rule in rules]
    for repeat in sorted({i for i in ids if ids.count(i) > 1} | {i for i in known if known.count(i) > 1}):
        yield f"the id {repeat} is used twice"
    used = set()
    for item in rules + pack["notes"]:
        label = item.get("id", item["title"])
        used |= set(item["sources"])
        for missing in sorted(set(item["sources"]) - set(known)):
            yield f"{label}: no source called {missing}"
        if item.get("action") == "warn" and "message" not in item:
            yield f"{label}: a warning needs a message"
    for spare in sorted(set(known) - used):
        yield f"the source {spare} is never used"
    for rule in pack["sender_rules"]:
        for sender in rule["examples"]["matches"]:
            if not sender_matches(rule, sender):
                yield f"{rule['id']}: should match {sender!r} but does not"
        for sender in rule["examples"]["does_not_match"]:
            if sender_matches(rule, sender):
                yield f"{rule['id']}: should not match {sender!r} but does"
    for rule in pack["number_rules"]:
        for series in NEVER_TOUCH.get(pack["country"], ()):
            touches = any(s.startswith(series) or series.startswith(s) for s in rule["starts_with"])
            if touches and rule["action"] != "leave_alone":
                yield f"{rule['id']}: the {series} series must be left alone (see docs/PACKS.md)"


def check(data, schema, file_name):
    try:
        pack = json.loads(data)
    except ValueError as problem:
        return [f"not valid JSON: {problem}"]
    return list(problems(pack, schema, schema)) or list(sense_problems(pack, file_name))


def load_all(folder):
    """Return {file name: bytes} for every pack, or stop if any pack is wrong."""
    folder = Path(folder)
    schema = json.loads((folder / "schema.json").read_text("utf-8"))
    found, wrong = {}, []
    for path in sorted(folder.glob("*.json")):
        if path.name == "schema.json":
            continue
        found[path.name] = path.read_bytes()
        wrong += [f"packs/{path.name}: {problem}" for problem in check(found[path.name], schema, path.name)]
    if wrong:
        raise StopRelease("Country packs need fixing:\n  " + "\n  ".join(wrong))
    if not found:
        raise StopRelease("There are no country packs.")
    return found
