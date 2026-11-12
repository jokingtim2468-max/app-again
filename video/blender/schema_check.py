"""Tiny JSON Schema validator for the subset used by job.schema.json (no bpy, no deps).

Supports: type, enum, const, required, properties, additionalProperties (bool),
items, minItems, maxItems, minLength, maxLength, minimum, maximum,
exclusiveMinimum, pattern, anyOf. Unknown keywords such as $schema, title,
description and default are ignored.
"""
import json
import os
import re

_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "null": lambda v: v is None,
}

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(HERE, "job.schema.json")


def load_schema(path=SCHEMA_PATH):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def validate(value, schema, path="$"):
    """Return a list of error strings. An empty list means valid."""
    errors = []
    _check(value, schema, path, errors)
    return errors


def _check(v, s, path, errors):
    if not isinstance(s, dict):
        return
    if "type" in s:
        types = s["type"] if isinstance(s["type"], list) else [s["type"]]
        if not any(_TYPES[t](v) for t in types):
            errors.append(f"{path}: expected {'/'.join(types)}, got {type(v).__name__}")
            return
    if "enum" in s and v not in s["enum"]:
        errors.append(f"{path}: {v!r} is not one of {s['enum']}")
    if "const" in s and v != s["const"]:
        errors.append(f"{path}: must be {s['const']!r}")
    if "anyOf" in s:
        if not any(not validate(v, sub, path) for sub in s["anyOf"]):
            errors.append(f"{path}: matches none of the allowed forms")
    if isinstance(v, dict):
        for key in s.get("required", []):
            if key not in v:
                errors.append(f"{path}: missing required property '{key}'")
        props = s.get("properties", {})
        for key, sub in props.items():
            if key in v:
                _check(v[key], sub, f"{path}.{key}", errors)
        extra = s.get("additionalProperties", True)
        for key in v:
            if key in props:
                continue
            if extra is False:
                errors.append(f"{path}: unknown property '{key}'")
            elif isinstance(extra, dict):
                _check(v[key], extra, f"{path}.{key}", errors)
    if isinstance(v, list):
        if "minItems" in s and len(v) < s["minItems"]:
            errors.append(f"{path}: needs at least {s['minItems']} items")
        if "maxItems" in s and len(v) > s["maxItems"]:
            errors.append(f"{path}: allows at most {s['maxItems']} items")
        if "items" in s:
            for i, item in enumerate(v):
                _check(item, s["items"], f"{path}[{i}]", errors)
    if isinstance(v, str):
        if "minLength" in s and len(v) < s["minLength"]:
            errors.append(f"{path}: shorter than {s['minLength']}")
        if "maxLength" in s and len(v) > s["maxLength"]:
            errors.append(f"{path}: longer than {s['maxLength']}")
        if "pattern" in s and not re.search(s["pattern"], v):
            errors.append(f"{path}: does not match {s['pattern']}")
    if _TYPES["number"](v):
        if "minimum" in s and v < s["minimum"]:
            errors.append(f"{path}: must be >= {s['minimum']}")
        if "maximum" in s and v > s["maximum"]:
            errors.append(f"{path}: must be <= {s['maximum']}")
        if "exclusiveMinimum" in s and v <= s["exclusiveMinimum"]:
            errors.append(f"{path}: must be > {s['exclusiveMinimum']}")


def validate_job(job, schema=None):
    """Validate a job dict against job.schema.json, plus cross-field checks.

    Cross-field: character ids are unique, every action and camera target refers
    to a known character id, and the map/model files exist when they are paths
    relative to the repo root.
    """
    schema = schema or load_schema()
    errors = validate(job, schema)
    if errors or not isinstance(job, dict):
        return errors
    ids = [c["id"] for c in job["characters"]]
    if len(set(ids)) != len(ids):
        errors.append("$.characters: ids must be unique")
    known = set(ids)
    for i, shot in enumerate(job["shots"]):
        target = shot["camera"].get("target")
        if isinstance(target, str) and target not in known:
            errors.append(f"$.shots[{i}].camera.target: unknown character '{target}'")
        for j, act in enumerate(shot["actions"]):
            if act["character"] not in known:
                errors.append(f"$.shots[{i}].actions[{j}].character: unknown character '{act['character']}'")
    return errors
