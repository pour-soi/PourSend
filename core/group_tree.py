from __future__ import annotations

from copy import deepcopy
from uuid import NAMESPACE_URL, uuid5

from .groups import (
    DEFAULT_GROUP,
    DEFAULT_GROUP_COLOR,
    GROUP_COLOR_PALETTE,
    group_name_key,
    next_group_color,
    group_name_error,
    normalize_group_colors,
    normalize_group_names,
    suggested_group_color,
)


LEGACY_GROUP_NAMESPACE = "https://poursend.app/groups/"
POURSEND_SUBGROUPS = ("Cantonese", "Mandarin", "English", "Cash", "Live In")
LEGACY_PALETTE = {
    "#6685a8", "#7d72a8", "#548b8b", "#739276", "#aa8750", "#b47768", "#a66f83", "#718096",
}


def _subgroup_names(parent: str, label: str) -> tuple[str, ...]:
    if parent == "Female" and label == "Live In":
        return ("FLive In", "live in")
    return (parent[0] + label,)


def group_display_name(records: list[dict], group_name: str) -> str:
    record = record_by_name(records, group_name)
    parent = record_by_id(records, record["parent_id"]) if record else None
    if parent and parent["name"] in ("Male", "Female"):
        for label in POURSEND_SUBGROUPS:
            if any(group_name_key(group_name) == group_name_key(name) for name in _subgroup_names(parent["name"], label)):
                return label
    return group_name


def group_display_path(records: list[dict], group_name: str) -> str:
    record = record_by_name(records, group_name)
    parent = record_by_id(records, record["parent_id"]) if record else None
    return f"{parent['name']} › {group_display_name(records, group_name)}" if parent else group_name


def prepare_poursend_groups(groups: list[str], settings: dict, *, first_run: bool = False) -> None:
    if settings.get("poursend_groups_prepared"):
        return
    saved = settings.get("group_tree")
    colors = normalize_group_colors(settings.get("group_colors"))
    records = normalize_group_tree(groups, saved, colors)
    by_key = {group_name_key(record["name"]): record for record in records}
    parents = ("Female", "Male")
    fresh = first_run and all(name == DEFAULT_GROUP for name in groups)
    if not fresh:
        matched = False
        for parent_name in parents:
            parent = record_by_name(records, parent_name)
            if not parent or parent["parent_id"]:
                return
            for label in POURSEND_SUBGROUPS:
                for name in _subgroup_names(parent_name, label):
                    child = by_key.get(group_name_key(name))
                    if child and child["parent_id"] in (None, parent["id"]) and not children_of(records, child["id"]):
                        matched = True
        if not matched:
            return

    if isinstance(saved, list):
        for item in saved:
            if isinstance(item, dict) and item.get("color"):
                colors[str(item.get("name"))] = item["color"]

    def apply_color(record):
        if not colors.get(record["name"]) or colors[record["name"]].lower() in LEGACY_PALETTE:
            record["color"] = suggested_group_color(record["name"]) or record["color"]

    for parent_name in parents:
        parent = record_by_name(records, parent_name) or add_group_record(records, parent_name)
        parent["expanded"] = True
        apply_color(parent)
        for label in POURSEND_SUBGROUPS:
            names = _subgroup_names(parent_name, label)
            candidates = [by_key[group_name_key(name)] for name in names if group_name_key(name) in by_key]
            if len(candidates) > 1 or any(
                group_name_key(child["name"]) == group_name_key(label) and child not in candidates
                for child in children_of(records, parent["id"])
            ):
                continue
            if candidates:
                child = candidates[0]
                if child["parent_id"] is None:
                    if not move_group_record(records, child["id"], parent["id"]):
                        continue
                elif child["parent_id"] != parent["id"]:
                    continue
            else:
                child = add_group_record(records, names[0], parent["id"])
            apply_color(child)
    groups[:] = [record["name"] for record in records]
    settings["group_tree"] = records
    settings["poursend_groups_prepared"] = True


def legacy_group_id(name: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"{LEGACY_GROUP_NAMESPACE}{name}"))


def new_group_id(existing_ids: set[str], name: str) -> str:
    seed = name
    suffix = 1
    while True:
        candidate = str(uuid5(NAMESPACE_URL, f"{LEGACY_GROUP_NAMESPACE}created/{seed}"))
        if candidate not in existing_ids:
            return candidate
        suffix += 1
        seed = f"{name}/{suffix}"


def normalize_group_tree(groups, value=None, legacy_colors=None) -> list[dict]:
    names = normalize_group_names(groups)
    saved = value if isinstance(value, list) else []
    by_name: dict[str, dict] = {}
    used_ids: set[str] = set()
    for raw in saved:
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name", "")).strip()
        group_id = str(raw.get("id", "")).strip()
        if not name or name not in names or not group_id or group_id in used_ids:
            continue
        color = raw.get("color")
        if color is not None:
            color = normalize_group_colors({"color": color}).get("color")
        by_name[name] = {
            "id": group_id,
            "name": name,
            "parent_id": str(raw.get("parent_id", "")).strip() or None,
            "color": color,
            "expanded": bool(raw.get("expanded", True)),
        }
        used_ids.add(group_id)

    legacy = normalize_group_colors(legacy_colors)
    assigned = {record["id"]: record["color"] for record in by_name.values() if record["color"]}
    records: list[dict] = []
    for name in names:
        record = by_name.get(name)
        if record is None:
            group_id = legacy_group_id(name)
            if group_id in used_ids:
                group_id = new_group_id(used_ids, name)
            color = DEFAULT_GROUP_COLOR if name == DEFAULT_GROUP else legacy.get(name)
            if color is None:
                color = next_group_color(assigned)
            record = {"id": group_id, "name": name, "parent_id": None, "color": color, "expanded": True}
            used_ids.add(group_id)
        records.append(record)
        if name == DEFAULT_GROUP:
            record["color"] = DEFAULT_GROUP_COLOR
        elif record["color"]:
            assigned[record["id"]] = record["color"]

    valid_ids = {record["id"] for record in records}
    for record in records:
        parent_id = record["parent_id"]
        parent = next((item for item in records if item["id"] == parent_id), None)
        if (
            record["name"] == DEFAULT_GROUP
            or parent_id not in valid_ids
            or parent_id == record["id"]
            or parent is None
            or parent.get("parent_id") is not None
            or parent["name"] == DEFAULT_GROUP
        ):
            record["parent_id"] = None
        if record["parent_id"] is not None and record["color"] is None:
            continue
        if record["color"] is None:
            record["color"] = next_group_color(assigned)
            assigned[record["id"]] = record["color"]
    return records


def serialize_group_tree(records: list[dict]) -> list[dict]:
    return deepcopy(records)


def record_by_id(records: list[dict], group_id: str | None) -> dict | None:
    return next((record for record in records if record["id"] == group_id), None)


def record_by_name(records: list[dict], name: str | None) -> dict | None:
    return next((record for record in records if record["name"] == name), None)


def children_of(records: list[dict], parent_id: str) -> list[dict]:
    return [record for record in records if record.get("parent_id") == parent_id]


def visible_group_records(records: list[dict]) -> list[tuple[dict, int]]:
    visible: list[tuple[dict, int]] = []
    for record in records:
        if record.get("parent_id") is not None:
            continue
        visible.append((record, 0))
        if record.get("expanded", True):
            visible.extend((child, 1) for child in children_of(records, record["id"]))
    return visible


def group_scope_names(records: list[dict], group_id: str | None) -> list[str]:
    record = record_by_id(records, group_id)
    if record is None:
        return []
    names = [record["name"]]
    if record.get("parent_id") is None:
        names.extend(child["name"] for child in children_of(records, record["id"]))
    return names


def resolved_group_color(records: list[dict], group_id: str) -> str:
    record = record_by_id(records, group_id)
    if record is None:
        return GROUP_COLOR_PALETTE[0]
    if record.get("color"):
        return record["color"]
    parent = record_by_id(records, record.get("parent_id"))
    return parent.get("color") if parent and parent.get("color") else GROUP_COLOR_PALETTE[0]


def add_group_record(records: list[dict], name: str, parent_id: str | None = None) -> dict | None:
    clean_name = name.strip()
    if group_name_error(clean_name, [record["name"] for record in records]):
        return None
    parent = record_by_id(records, parent_id)
    if parent_id and (parent is None or parent["name"] == DEFAULT_GROUP or parent.get("parent_id") is not None):
        return None
    group_id = new_group_id({record["id"] for record in records}, clean_name)
    color = None if parent_id else next_group_color({r["id"]: resolved_group_color(records, r["id"]) for r in records})
    record = {"id": group_id, "name": clean_name, "parent_id": parent_id, "color": color, "expanded": True}
    records.append(record)
    if parent:
        parent["expanded"] = True
    return record


def move_group_record(records: list[dict], group_id: str, parent_id: str | None) -> bool:
    record = record_by_id(records, group_id)
    parent = record_by_id(records, parent_id)
    if record is None or record["name"] == DEFAULT_GROUP or group_id == parent_id:
        return False
    if parent_id and (parent is None or parent["name"] == DEFAULT_GROUP or parent.get("parent_id") is not None):
        return False
    if children_of(records, group_id) and parent_id is not None:
        return False
    inherited_color = resolved_group_color(records, group_id)
    record["parent_id"] = parent_id
    if parent:
        parent["expanded"] = True
    if parent_id is None and record.get("color") is None:
        record["color"] = inherited_color
    return True


def remove_group_records(records: list[dict], group_id: str, promote_children: bool) -> list[dict]:
    removed = [record for record in records if record["id"] == group_id]
    children = children_of(records, group_id)
    removed_ids = {group_id}
    if promote_children:
        for child in children:
            child["parent_id"] = None
            if child.get("color") is None:
                child["color"] = resolved_group_color(records, group_id)
    else:
        removed_ids.update(child["id"] for child in children)
        removed.extend(children)
    records[:] = [record for record in records if record["id"] not in removed_ids]
    return removed
