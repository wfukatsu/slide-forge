#!/usr/bin/env python3
"""Load, validate, and render reusable single-slide templates."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_ROOT = ROOT / "slide-templates"
MANIFEST_PATH = TEMPLATE_ROOT / "manifest.json"


class SlideTemplateError(ValueError):
    pass


DENSITIES = ("print", "presentation")
# Optional branches: a template may add them, and one without falls back.
# "consulting" is the read-alone page of templates/consulting-16x9.json
# (references/consulting-format.md); without it the print branch is used.
OPTIONAL_DENSITIES = {"consulting": "print"}
ALL_DENSITIES = DENSITIES + tuple(OPTIONAL_DENSITIES)


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SlideTemplateError(f"not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SlideTemplateError(f"invalid JSON: {path}: {exc}") from exc


_MANIFEST_FIELDS = ("id", "displayName", "pack", "category", "path")

# The manifest is read once per process. Every load_template() goes through it,
# so a 92-template sweep would otherwise re-read and re-validate the same file
# 92 times over. Template bodies are deliberately *not* cached: callers get a
# fresh dict they are free to resolve densities on and edit.
_MANIFEST_CACHE: dict | None = None
_BY_ID: dict[str, dict] = {}


def clear_cache() -> None:
    """Drop the cached manifest and label resources.

    For tests, and for tools that rewrite those files in place — the label
    extractor rewrites `i18n/*.json`, so a stale table here would hand it back
    the words it just replaced.
    """
    global _MANIFEST_CACHE
    _MANIFEST_CACHE = None
    _BY_ID.clear()
    _LABELS.clear()


def load_manifest() -> dict:
    global _MANIFEST_CACHE
    if _MANIFEST_CACHE is None:
        _MANIFEST_CACHE = _validate_manifest(_read_json(MANIFEST_PATH))
        _BY_ID.update({entry["id"]: entry for entry in _MANIFEST_CACHE["templates"]})
    return _MANIFEST_CACHE


def _validate_manifest(manifest: Any) -> dict:
    if manifest.get("schemaVersion") != 1:
        raise SlideTemplateError("manifest.schemaVersion must be 1")
    entries = manifest.get("templates")
    if not isinstance(entries, list):
        raise SlideTemplateError("manifest.templates must be an array")
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise SlideTemplateError(f"manifest.templates[{i}] must be an object")
        missing = [key for key in _MANIFEST_FIELDS
                   if not isinstance(entry.get(key), str) or not entry[key]]
        if missing:
            raise SlideTemplateError(
                f"manifest.templates[{i}]: missing or non-string: {', '.join(missing)}")
        if not isinstance(entry.get("tags", []), list):
            raise SlideTemplateError(f"manifest.templates[{i}]: tags must be an array")
    duplicates = sorted(i for i, n in Counter(e["id"] for e in entries).items() if n > 1)
    if duplicates:
        raise SlideTemplateError(
            f"manifest contains duplicate ids: {', '.join(duplicates)}")
    return manifest


def template_entries(*, pack: str | None = None) -> list[dict]:
    entries = load_manifest()["templates"]
    return [entry for entry in entries if pack is None or entry.get("pack") == pack]


def template_entry(template_id: str) -> dict:
    load_manifest()
    entry = _BY_ID.get(template_id)
    if entry is None:
        raise SlideTemplateError(f"unknown slide template: {template_id}")
    return entry


def load_template(template_id: str) -> tuple[dict, Path]:
    entry = template_entry(template_id)
    path = TEMPLATE_ROOT / entry["path"]
    return _read_json(path), path


def load_example(template_id: str, density: str | None = None) -> tuple[dict, Path]:
    template, path = load_template(template_id)
    example_name = None
    examples = template.get("examples")
    if density is not None and isinstance(examples, dict):
        example_name = examples.get(density)
        if example_name is None and density in OPTIONAL_DENSITIES:
            example_name = examples.get(OPTIONAL_DENSITIES[density])
    if example_name is None:
        example_name = template.get("example", "example.json")
    example_path = path.parent / example_name
    return _read_json(example_path), example_path


def _is_density_scalar(value: Any) -> bool:
    return isinstance(value, (str, int, float, bool))


def _check_density_branch(name: str, value: Any) -> None:
    # A branch may only hold scalars or flat arrays of scalars: both densities
    # must share the identical figure skeleton and slot mapping, so the resolved
    # template stays an ordinary schemaVersion-1 template.
    if _is_density_scalar(value):
        return
    if isinstance(value, list) and all(_is_density_scalar(item) for item in value):
        return
    raise SlideTemplateError(
        f"$density.{name} must be a scalar or an array of scalars")


def _walk_density(node: Any, density: str | None, found: list[bool]) -> Any:
    if isinstance(node, dict):
        if "$density" in node:
            found[0] = True
            if len(node) != 1:
                siblings = ", ".join(sorted(set(node) - {"$density"}))
                raise SlideTemplateError(
                    f"$density object must have no sibling keys, found: {siblings}")
            branches = node["$density"]
            if (not isinstance(branches, dict)
                    or not set(DENSITIES) <= set(branches) <= set(ALL_DENSITIES)):
                raise SlideTemplateError(
                    f"$density must carry the keys {', '.join(DENSITIES)}, "
                    f"and may add {', '.join(OPTIONAL_DENSITIES)}")
            for name, value in branches.items():
                _check_density_branch(name, value)
            if density is None:
                return node
            return branches[density if density in branches
                            else OPTIONAL_DENSITIES[density]]
        return {key: _walk_density(value, density, found) for key, value in node.items()}
    if isinstance(node, list):
        return [_walk_density(value, density, found) for value in node]
    return node


def declared_densities(template: dict) -> tuple[str, ...]:
    """The densities a template can resolve to: DENSITIES if it uses any
    `$density` token, else empty. Raises on malformed tokens."""
    found = [False]
    _walk_density(template, None, found)
    return DENSITIES if found[0] else ()


def resolve_density(template: dict, density: str) -> dict:
    """Replace every `$density` token with its branch for the given density."""
    if density not in ALL_DENSITIES:
        raise SlideTemplateError(
            f"unknown density: {density!r} (expected one of {', '.join(ALL_DENSITIES)})")
    found = [False]
    return _walk_density(template, density, found)


def _apply_density(template: dict, density: str | None) -> dict:
    if not declared_densities(template):
        return template                    # density is a no-op without tokens
    if density is None:
        density = template.get("defaultDensity")
        if density not in DENSITIES:
            raise SlideTemplateError(
                "template uses $density but declares no valid defaultDensity")
    return resolve_density(template, density)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate_scalar(name: str, value: Any, spec: dict) -> list[str]:
    problems: list[str] = []
    kind = spec.get("type")
    valid = {
        "string": isinstance(value, str),
        "number": _is_number(value),
        "integer": isinstance(value, int) and not isinstance(value, bool),
        "boolean": isinstance(value, bool),
    }.get(kind)
    if valid is None:
        return [f"slot {name}: unknown type {kind!r}"]
    if not valid:
        return [f"slot {name}: expected {kind}, got {type(value).__name__}"]
    if isinstance(value, str):
        if spec.get("minLength") is not None and len(value) < spec["minLength"]:
            problems.append(f"slot {name}: shorter than minLength")
        if spec.get("maxLength") is not None and len(value) > spec["maxLength"]:
            problems.append(f"slot {name}: longer than maxLength")
    if _is_number(value):
        if spec.get("minimum") is not None and value < spec["minimum"]:
            problems.append(f"slot {name}: below minimum {spec['minimum']}")
        if spec.get("maximum") is not None and value > spec["maximum"]:
            problems.append(f"slot {name}: above maximum {spec['maximum']}")
    return problems


# Constraints that describe a leaf value. They cascade through every array level
# down to the scalars, so `string[][]` with maxLength bounds each cell.
_ITEM_CONSTRAINTS = ("minimum", "maximum", "minLength", "maxLength")


def _item_spec(kind: str, spec: dict) -> dict | None:
    """Spec for one element of an array-typed slot, or None when unconstrained."""
    inherited = {k: spec[k] for k in _ITEM_CONSTRAINTS if k in spec}
    declared = spec.get("items")
    if declared is not None:
        if not isinstance(declared, dict):
            return {"type": None}          # reported as "items.type is required"
        # An explicit `items` wins, but still inherits leaf constraints it does
        # not set itself, so maxLength and a row-length bound can coexist.
        return {**inherited, **declared}
    if kind.endswith("[]"):
        return {"type": kind[:-2], **inherited}
    return None


def _check_match_length(name: str, value: list, spec: dict, values: dict | None) -> list[str]:
    """`matchLength` ties this list's length to another slot's length."""
    target = spec.get("matchLength")
    if target is None:
        return []
    if values is None or target not in values:
        return [f"slot {name}: matchLength references unknown slot {target!r}"]
    reference = values[target]
    if not isinstance(reference, list):
        return []                          # the referenced slot's own type error
    if len(value) != len(reference):
        return [f"slot {name}: has {len(value)} entries but {target} has "
                f"{len(reference)}"]
    return []


def _validate_array(name: str, value: Any, spec: dict, kind: str,
                    values: dict | None) -> list[str]:
    if not isinstance(value, list):
        return [f"slot {name}: expected {kind}, got {type(value).__name__}"]
    problems: list[str] = []
    if spec.get("minItems") is not None and len(value) < spec["minItems"]:
        problems.append(f"slot {name}: fewer than minItems {spec['minItems']}")
    if spec.get("maxItems") is not None and len(value) > spec["maxItems"]:
        problems.append(f"slot {name}: more than maxItems {spec['maxItems']}")
    problems.extend(_check_match_length(name, value, spec, values))
    child_spec = _item_spec(kind, spec)
    if child_spec is None:
        return problems
    if not isinstance(child_spec.get("type"), str):
        return problems + [f"slot {name}: items.type is required"]
    for i, item in enumerate(value):
        problems.extend(_validate_value(f"{name}[{i}]", item, child_spec, values))
    return problems


def _validate_tuple(name: str, value: Any, spec: dict, values: dict | None) -> list[str]:
    fields = spec.get("fields")
    if not isinstance(fields, list) or not fields:
        return [f"slot {name}: tuple requires a non-empty fields array"]
    if not isinstance(value, list):
        return [f"slot {name}: expected tuple, got {type(value).__name__}"]
    if len(value) != len(fields):
        return [f"slot {name}: expected {len(fields)} entries, got {len(value)}"]
    problems: list[str] = []
    for i, (item, field) in enumerate(zip(value, fields)):
        if not isinstance(field, dict):
            problems.append(f"slot {name}: fields[{i}] must be an object")
            continue
        problems.extend(_validate_value(f"{name}[{i}]", item, field, values))
    return problems


def _validate_value(name: str, value: Any, spec: dict,
                    values: dict | None = None) -> list[str]:
    kind = spec.get("type")
    if not isinstance(kind, str):
        return [f"slot {name}: type is required"]
    if kind == "tuple":
        return _validate_tuple(name, value, spec, values)
    if kind == "array" or kind.endswith("[]"):
        return _validate_array(name, value, spec, kind, values)
    return _validate_scalar(name, value, spec)


def _collect_references(node: Any, refs: set[str]) -> None:
    if isinstance(node, dict):
        if "$slot" in node:
            if len(node) != 1:
                siblings = ", ".join(sorted(set(node) - {"$slot"}))
                raise SlideTemplateError(
                    f"$slot object must have no sibling keys, found: {siblings}")
            name = node["$slot"]
            if not isinstance(name, str):
                raise SlideTemplateError(f"$slot must name a slot as a string, got {name!r}")
            refs.add(name)
            return
        for value in node.values():
            _collect_references(value, refs)
    elif isinstance(node, list):
        for value in node:
            _collect_references(value, refs)


def slot_references(slide: Any) -> set[str]:
    """Every slot name the slide references. Raises on malformed `$slot` objects."""
    refs: set[str] = set()
    _collect_references(slide, refs)
    return refs


# Figures whose element width is fixed by a sibling key: figure type ->
# (width key, element key, what one element is called). The drawing primitives
# raise on a mismatch (charts.py table / vbars_grouped), so deriving the rule
# from the slide keeps the slot contract in step with the figure automatically —
# editing a literal `headers` list re-tightens the row width with no template edit.
_ARITY_FIGURES = {
    "table": ("headers", "rows", "column"),
}


def _slot_name(node: Any) -> str | None:
    if isinstance(node, dict) and len(node) == 1 and isinstance(node.get("$slot"), str):
        return node["$slot"]
    return None


def _iter_figures(node: Any):
    if isinstance(node, dict):
        if isinstance(node.get("type"), str):
            yield node
        for value in node.values():
            yield from _iter_figures(value)
    elif isinstance(node, list):
        for value in node:
            yield from _iter_figures(value)


def arity_rules(slide: Any) -> list[dict]:
    """Element-width rules the slide's figures impose on the slots they consume."""
    rules: list[dict] = []
    for figure in _iter_figures(slide):
        spec = _ARITY_FIGURES.get(figure.get("type"))
        if spec is None:
            continue
        width_key, element_key, unit = spec
        target = _slot_name(figure.get(element_key))
        if target is None:
            continue                       # literal rows: the engine checks them
        width = figure.get(width_key)
        rule = {"slot": target, "unit": unit, "via": f"{figure['type']}.{width_key}"}
        if isinstance(width, list):
            rules.append({**rule, "length": len(width)})
        elif (name := _slot_name(width)) is not None:
            rules.append({**rule, "lengthOf": name})
    return rules


def _check_arity(rules: list[dict], values: dict) -> list[str]:
    problems: list[str] = []
    for rule in rules:
        rows = values.get(rule["slot"])
        if not isinstance(rows, list):
            continue                       # type errors are reported by the slot pass
        if "length" in rule:
            expected: Any = rule["length"]
        else:
            reference = values.get(rule["lengthOf"])
            if not isinstance(reference, list):
                continue
            expected = len(reference)
        for i, row in enumerate(rows):
            if isinstance(row, list) and len(row) != expected:
                unit = rule["unit"] + ("" if len(row) == 1 else "s")
                problems.append(
                    f"slot {rule['slot']}[{i}]: has {len(row)} {unit} but "
                    f"{rule['via']} needs {expected}")
    return problems


def resolve_values(slots: dict, data: dict) -> dict:
    """Input merged over the declared defaults."""
    values = {name: spec["default"] for name, spec in slots.items()
              if isinstance(spec, dict) and "default" in spec}
    values.update(data)
    return values


def validate_input(template: dict, data: dict) -> list[str]:
    if not isinstance(data, dict):
        return ["input must be an object"]
    slots = template.get("slots")
    if not isinstance(slots, dict):
        return ["template.slots must be an object"]
    problems: list[str] = []
    unknown = sorted(set(data) - set(slots))
    if unknown:
        problems.append(f"unknown input slots: {', '.join(unknown)}")
    values = resolve_values(slots, data)
    for name, spec in slots.items():
        if not isinstance(spec, dict):
            problems.append(f"slot {name}: spec must be an object")
            continue
        if name not in data:
            if spec.get("required", False) and "default" not in spec:
                problems.append(f"missing required slot: {name}")
            continue
        problems.extend(_validate_value(name, data[name], spec, values))
    # A reference the render step could not resolve is an error here, not a
    # crash later: validate_input and render_template must agree.
    slide = template.get("slide")
    try:
        refs = slot_references(slide)
    except SlideTemplateError as exc:
        return problems + [str(exc)]
    problems.extend(_check_arity(arity_rules(slide), values))
    for name in sorted(refs):
        spec = slots.get(name)
        if not isinstance(spec, dict):
            problems.append(f"slide references undeclared slot: {name}")
        elif (name not in data and "default" not in spec
                and not spec.get("required", False)):
            # Required-and-missing is already reported above; this catches the
            # optional slot that nothing can fill.
            problems.append(f"slot {name} is used by the slide but has no value")
    return problems


LABELS_DIR = TEMPLATE_ROOT / "i18n"
DEFAULT_LANG = "ja"
_LABELS: dict[str, dict] = {}


def labels(lang: str) -> dict:
    """The slide-facing label resource for one language.

    These are the words a template prints on the slide itself — table headers,
    axis ends, callout labels. They are deliberately **not** handled by
    `_i18n.t()`, which localizes runtime CLI messages only; slide text is deck
    content and needs a resource the deck author can translate per language.
    """
    if lang not in _LABELS:
        path = LABELS_DIR / f"{lang}.json"
        table = _read_json(path) if path.exists() else {}
        if not isinstance(table, dict):
            raise SlideTemplateError(f"{path}: label resource must be an object")
        _LABELS[lang] = table
    return _LABELS[lang]


def resolve_label(key: str, lang: str) -> str:
    """One label, falling back to the default language rather than blanking it.

    A language whose resource is incomplete still renders a usable slide: the
    missing entry comes out in the default language instead of vanishing, which
    is what a reviewer needs to see in order to fix it.
    """
    table = labels(lang)
    if key in table:
        return table[key]
    if lang != DEFAULT_LANG:
        base = labels(DEFAULT_LANG)
        if key in base:
            return base[key]
    raise SlideTemplateError(f"no label for key: {key!r} (lang {lang!r})")


def _render_node(node: Any, values: dict, lang: str = DEFAULT_LANG) -> Any:
    if isinstance(node, dict):
        if "$slot" in node:
            name = node["$slot"]
            if name not in values:
                raise SlideTemplateError(f"no value for slot: {name}")
            return values[name]
        if "$t" in node:
            if len(node) != 1:
                siblings = ", ".join(sorted(set(node) - {"$t"}))
                raise SlideTemplateError(
                    f"$t object must have no sibling keys, found: {siblings}")
            key = node["$t"]
            if not isinstance(key, str):
                raise SlideTemplateError(
                    f"$t must name a label as a string, got {key!r}")
            return resolve_label(key, lang)
        return {key: _render_node(value, values, lang) for key, value in node.items()}
    if isinstance(node, list):
        return [_render_node(value, values, lang) for value in node]
    return node


def render_template(template: dict, data: dict, *, density: str | None = None,
                    lang: str | None = None) -> dict:
    # Resolve density before anything reads a constraint value: pre-resolution
    # a densitized maxItems is a dict and would crash the comparisons.
    template = _apply_density(template, density)
    # A slot default can be a label too ("件", "Out of scope"), and it prints on
    # the slide exactly like one. Resolve those before validate_input runs, so
    # it type-checks the finished string rather than a {"$t": …} object.
    slots = template.get("slots")
    if isinstance(slots, dict):
        template = dict(template)
        template["slots"] = {
            name: (dict(spec, default=_render_node(spec["default"], {},
                                                   lang or DEFAULT_LANG))
                   if isinstance(spec, dict) and "default" in spec else spec)
            for name, spec in slots.items()
        }
    problems = validate_input(template, data)
    if problems:
        raise SlideTemplateError("; ".join(problems))
    refs = slot_references(template.get("slide"))
    unused_required = sorted(name for name, spec in template["slots"].items()
                             if spec.get("required") and name not in refs)
    if unused_required:
        raise SlideTemplateError(
            f"required slots are not mapped into slide: {', '.join(unused_required)}")
    values = resolve_values(template["slots"], data)
    slide = _render_node(template.get("slide"), values, lang or DEFAULT_LANG)
    if not isinstance(slide, dict) or "layout" not in slide:
        raise SlideTemplateError("rendered slide must be an object with layout")
    # Where the page came from: a deck template with a format can then adapt
    # it (formats/consulting.json moves the title into its title slot)
    slide["$slideTemplate"] = {"id": template.get("id"),
                               "density": density or template.get("defaultDensity")}
    return slide


INFERENCE_LEVELS = {"strategic", "descriptive", "diagnostic", "predictive", "causal"}


def validate_template_record(template: dict, entry: dict, path: Path) -> list[str]:
    problems: list[str] = []
    required = {"schemaVersion", "id", "displayName", "pack", "category",
                "description", "slots", "slide"}
    missing = sorted(required - set(template))
    if missing:
        problems.append(f"{path}: missing keys: {', '.join(missing)}")
        return problems
    if template.get("schemaVersion") != 1:
        problems.append(f"{path}: schemaVersion must be 1")
    for key in ("id", "pack", "displayName", "category"):
        if template.get(key) != entry.get(key):
            problems.append(f"{path}: {key} does not match manifest "
                            f"({template.get(key)!r} vs {entry.get(key)!r})")
    if not isinstance(template.get("description"), str) or not template["description"]:
        problems.append(f"{path}: description must be a non-empty string")
    level = template.get("inferenceLevel")
    if level is not None and level not in INFERENCE_LEVELS:
        problems.append(f"{path}: inferenceLevel must be one of "
                        f"{', '.join(sorted(INFERENCE_LEVELS))}")
    try:
        densities = declared_densities(template)
    except SlideTemplateError as exc:
        problems.append(f"{path}: {exc}")
        densities = ()
    default_density = template.get("defaultDensity")
    if densities and default_density not in DENSITIES:
        problems.append(f"{path}: templates with $density must declare "
                        f"defaultDensity as one of {', '.join(DENSITIES)}")
    if not densities and default_density is not None:
        problems.append(f"{path}: defaultDensity is declared but the template "
                        f"has no $density tokens")
    examples = template.get("examples")
    if examples is not None:
        if not densities:
            problems.append(f"{path}: examples requires $density tokens")
        elif (not isinstance(examples, dict)
                or not set(examples) <= set(ALL_DENSITIES)
                or not all(isinstance(v, str) and v for v in examples.values())):
            problems.append(f"{path}: examples must map densities "
                            f"({', '.join(ALL_DENSITIES)}) to file names")
    slots = template.get("slots")
    slide = template.get("slide")
    if not isinstance(slots, dict):
        problems.append(f"{path}: slots must be an object")
    if not isinstance(slide, dict):
        problems.append(f"{path}: slide must be an object")
    if not isinstance(slots, dict) or not isinstance(slide, dict):
        return problems
    for name, spec in slots.items():
        if not isinstance(spec, dict):
            problems.append(f"{path}: slot {name} must be an object")
        elif not isinstance(spec.get("type"), str):
            problems.append(f"{path}: slot {name} must declare a string type")
    try:
        refs = slot_references(slide)
    except SlideTemplateError as exc:
        return problems + [f"{path}: {exc}"]
    for name in sorted(refs - set(slots)):
        problems.append(f"{path}: slide references undeclared slot: {name}")
    for name in sorted(set(slots) - refs):
        problems.append(f"{path}: slot {name} is declared but never used by the slide")
    for name in sorted(refs & set(slots)):
        spec = slots[name]
        if (isinstance(spec, dict) and not spec.get("required", False)
                and "default" not in spec):
            problems.append(f"{path}: optional slot {name} is used by the slide "
                            f"but has no default")
    return problems
