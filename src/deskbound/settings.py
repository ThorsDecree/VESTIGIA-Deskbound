"""Local scene persistence; a damaged settings file falls back safely."""
from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
import os
import re
from pathlib import Path
import tempfile

from .scene import COUCH_SEATS, POND_SEATS, couch_seats_in_bounds, pond_seats_in_bounds

# Covers 64 instances with 1,024-character Unicode paths and 16 wardrobe
# choices each, including JSON's worst-case escaped Unicode representation.
MAX_SETTINGS_BYTES = 1_400_000
MAX_INSTANCES = 64
LEGACY_INSTANCE_LIMIT = 20


@dataclass(eq=True)
class InstanceSettings:
    x: int | None = None
    y: int | None = None
    scale: float = 1.0
    visible: bool = True
    topmost: bool = True
    click_through: bool = False
    frequency: float = 1.0
    pack: str = "example"
    motion: bool = True
    wardrobe_pack: str | None = None
    wardrobe: dict[str, str] = field(default_factory=dict)


@dataclass(eq=True)
class CouchSettings:
    x: int
    y: int
    scale: float = 1.0
    seats: dict[str, int] = field(default_factory=dict)


@dataclass(eq=True)
class PondSettings:
    x: int
    y: int
    scale: float = 1.0
    seats: dict[str, int] = field(default_factory=dict)
    motion: bool = True


def settings_path():
    root = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CONFIG_HOME")
    return (Path(root) if root else Path.home() / ".config") / "VESTIGIA" / "Deskbound" / "settings.json"


def _read_instance(item):
    if not isinstance(item, dict):
        raise ValueError("instance must be an object")
    # Wardrobe lives in a separately validated root-level extension. Never let
    # injected instance fields bypass that validation.
    row = {key: value for key, value in item.items() if key not in ("wardrobe", "wardrobe_pack")}
    result = InstanceSettings(**row)
    if any(v is not None and (type(v) is not int or abs(v) > 1_000_000) for v in (result.x, result.y)):
        raise ValueError("invalid position")
    if any(type(v) is not bool for v in (result.visible, result.topmost, result.click_through, result.motion)):
        raise ValueError("invalid toggle")
    if any(type(v) not in (float, int) or not math.isfinite(v) for v in (result.scale, result.frequency)):
        raise ValueError("invalid numeric setting")
    if not .25 <= result.scale <= 3 or not 0 <= result.frequency <= 4:
        raise ValueError("setting outside safe range")
    if not isinstance(result.pack, str) or len(result.pack) > 1024:
        raise ValueError("invalid pack")
    return result


def _read_group(data, *, minimum, maximum):
    rows = data.get("instances")
    if not isinstance(rows, list) or not minimum <= len(rows) <= maximum:
        raise ValueError("invalid instance group")
    instances = [_read_instance(item) for item in rows]
    if "motion" in data:
        motion = data["motion"]
        if not isinstance(motion, list) or len(motion) != len(instances):
            motion = [False] * len(instances)
        for instance, enabled in zip(instances, motion):
            instance.motion = enabled if type(enabled) is bool else False
    wardrobe = data.get("wardrobe")
    if isinstance(wardrobe, list) and len(wardrobe) == len(instances):
        for instance, saved in zip(instances, wardrobe):
            if not isinstance(saved, dict) or set(saved) != {"pack", "choices"}:
                continue
            pack_id, choices = saved["pack"], saved["choices"]
            if not isinstance(pack_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,127}", pack_id):
                continue
            if not isinstance(choices, dict) or len(choices) > 16:
                continue
            if any(not isinstance(k, str) or not isinstance(v, str) or
                   not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", k) or
                   not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", v)
                   for k, v in choices.items()):
                continue
            instance.wardrobe_pack, instance.wardrobe = pack_id, choices
    return instances


def _read_data(path):
    path = Path(path)
    if path.stat().st_size > MAX_SETTINGS_BYTES:
        raise ValueError("settings too large")
    return json.loads(path.read_text(encoding="utf-8"))


def _read_instances(data):
    if data.get("schema") != 1:
        raise ValueError("unsupported settings")
    instances = _read_group(data, minimum=1, maximum=LEGACY_INSTANCE_LIMIT)
    overflow = data.get("overflow")
    if isinstance(overflow, dict):
        try:
            instances.extend(_read_group(overflow, minimum=0, maximum=MAX_INSTANCES - len(instances)))
        except (ValueError, TypeError, KeyError, AttributeError):
            # Keep the legacy portion usable; a large-scene backup is retained.
            pass
    return instances


def _read_couch(data, instances):
    try:
        if data.get("schema") != 1 or not isinstance(data.get("couch"), dict):
            return None
        raw = data["couch"]
        x, y, scale = raw.get("x"), raw.get("y"), raw.get("scale")
        if (any(type(v) is not int or abs(v) > 1_000_000 for v in (x, y)) or
                type(scale) not in (int, float) or not .5 <= scale <= 2 or not math.isfinite(scale)):
            return None
        if not couch_seats_in_bounds(CouchSettings(x, y, scale)):
            return None
        saved = raw.get("seats", {})
        if not isinstance(saved, dict):
            return CouchSettings(x, y, scale)
        candidates = {}
        for seat, entry in saved.items():
            if seat not in COUCH_SEATS or not isinstance(entry, dict) or set(entry) != {"index", "pack"}:
                continue
            index = entry["index"]
            if (type(index) is int and 0 <= index < len(instances) and
                    isinstance(entry["pack"], str) and instances[index].pack == entry["pack"]):
                candidates[seat] = index
        seats = {seat: index for seat, index in candidates.items() if list(candidates.values()).count(index) == 1}
        return CouchSettings(x, y, scale, seats)
    except (ValueError, TypeError, KeyError, AttributeError):
        return None


def _read_pond(data, instances, couch):
    raw = data.get("pond")
    if not isinstance(raw, dict):
        return None
    x, y, scale, motion = raw.get("x"), raw.get("y"), raw.get("scale"), raw.get("motion", True)
    if (any(type(v) is not int or abs(v) > 1_000_000 for v in (x, y)) or
            type(scale) not in (int, float) or not .5 <= scale <= 2 or not math.isfinite(scale) or
            type(motion) is not bool):
        return None
    pond = PondSettings(x, y, scale, motion=motion)
    if not pond_seats_in_bounds(pond):
        return None
    candidates = {}
    saved = raw.get("seats", {})
    if not isinstance(saved, dict):
        return pond
    occupied = set(couch.seats.values()) if couch else set()
    for seat, entry in saved.items():
        if seat not in POND_SEATS or not isinstance(entry, dict) or set(entry) != {"index", "pack"}:
            continue
        index = entry["index"]
        if (type(index) is int and 0 <= index < len(instances) and index not in occupied and
                isinstance(entry["pack"], str) and instances[index].pack == entry["pack"]):
            candidates[seat] = index
    pond.seats = {seat: index for seat, index in candidates.items()
                  if list(candidates.values()).count(index) == 1}
    return pond


def _pack_signature(instances):
    packs = json.dumps([item.pack for item in instances], ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(packs.encode("ascii")).hexdigest()


def _read_z_order(data, instances):
    default = list(range(len(instances)))
    raw = data.get("stacking")
    if (not isinstance(raw, dict) or set(raw) != {"order", "packs_sha256"} or
            raw["packs_sha256"] != _pack_signature(instances)):
        return default, False
    order = raw["order"]
    if not isinstance(order, list) or any(type(index) is not int for index in order):
        return default, False
    return (order, True) if sorted(order) == default else (default, False)


def load_desktop_scene(path):
    """Read characters, furniture, and stacking from one saved snapshot."""
    try:
        data = _read_data(path)
        instances = _read_instances(data)
        couch = _read_couch(data, instances)
        order, has_custom_order = _read_z_order(data, instances)
        return instances, couch, _read_pond(data, instances, couch), order, has_custom_order
    except (OSError, ValueError, TypeError, KeyError, AttributeError, json.JSONDecodeError):
        return [InstanceSettings()], None, None, [0], False


def load_scene(path):
    """Compatibility view of the companions and optional couch."""
    instances, couch, _, _, _ = load_desktop_scene(path)
    return instances, couch


def load_settings(path):
    return load_scene(path)[0]


def load_couch_settings(path, instances):
    """Read an optional couch without making old or damaged scenes unusable."""
    try:
        return _read_couch(_read_data(path), instances)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, json.JSONDecodeError):
        return None


def _replace_settings(path, payload):
    fd, temporary = tempfile.mkstemp(prefix=".deskbound-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as output:
            output.write(payload)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _matches_backup(path, backup):
    # The previous successful large-scene save writes identical bytes to both
    # files. Any divergence can signal a downgrade, partial write or damaged
    # extension, including corruption that the tolerant reader would repair.
    try:
        if path.stat().st_size > MAX_SETTINGS_BYTES or backup.stat().st_size > MAX_SETTINGS_BYTES:
            return False
        return path.read_bytes() == backup.read_bytes()
    except FileNotFoundError:
        return False


def _preserve_recovery_copy(path, backup):
    with backup.open("rb") as source:
        content = source.read(MAX_SETTINGS_BYTES + 1)
    if len(content) > MAX_SETTINGS_BYTES:
        raise OSError("existing full-scene backup is too large")
    fd, recovery = tempfile.mkstemp(prefix=path.name + ".recovery-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(content)
    except OSError:
        if os.path.exists(recovery):
            os.unlink(recovery)
        raise


def save_settings(path, instances, *, couch=None, pond=None, z_order=None, has_custom_order=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    instances = list(instances)
    # Older v1 readers see the first 20 rows and ignore the overflow extension.
    rows, motion, wardrobe = [], [], []
    for instance in instances:
        row = asdict(instance)
        row.pop("motion")
        choices = row.pop("wardrobe")
        pack_id = row.pop("wardrobe_pack")
        rows.append(row)
        motion.append(instance.motion)
        wardrobe.append({"pack": pack_id, "choices": choices})
    if not 1 <= len(rows) <= MAX_INSTANCES:
        raise ValueError("invalid number of companions")
    end = LEGACY_INSTANCE_LIMIT
    data = {"schema": 1, "instances": rows[:end], "motion": motion[:end], "wardrobe": wardrobe[:end]}
    if len(rows) > end:
        data["overflow"] = {"instances": rows[end:], "motion": motion[end:], "wardrobe": wardrobe[end:]}
    if couch is not None:
        if (not isinstance(couch, CouchSettings) or
                any(type(v) is not int or abs(v) > 1_000_000 for v in (couch.x, couch.y)) or
                type(couch.scale) not in (int, float) or not .5 <= couch.scale <= 2 or not math.isfinite(couch.scale) or
                not couch_seats_in_bounds(couch) or
                not isinstance(couch.seats, dict) or any(seat not in COUCH_SEATS or type(index) is not int or
                not 0 <= index < len(instances) for seat, index in couch.seats.items()) or
                len(set(couch.seats.values())) != len(couch.seats)):
            raise ValueError("invalid couch settings")
        data["couch"] = {"x": couch.x, "y": couch.y, "scale": couch.scale,
                         "seats": {seat: {"index": index, "pack": instances[index].pack}
                                   for seat, index in couch.seats.items()}}
    if pond is not None:
        if (not isinstance(pond, PondSettings) or
                any(type(v) is not int or abs(v) > 1_000_000 for v in (pond.x, pond.y)) or
                type(pond.scale) not in (int, float) or not .5 <= pond.scale <= 2 or not math.isfinite(pond.scale) or
                not pond_seats_in_bounds(pond) or type(pond.motion) is not bool or
                not isinstance(pond.seats, dict) or any(seat not in POND_SEATS or type(index) is not int or
                not 0 <= index < len(instances) for seat, index in pond.seats.items()) or
                len(set(pond.seats.values())) != len(pond.seats) or
                (couch is not None and set(pond.seats.values()) & set(couch.seats.values()))):
            raise ValueError("invalid pond settings")
        data["pond"] = {"x": pond.x, "y": pond.y, "scale": pond.scale, "motion": pond.motion,
                        "seats": {seat: {"index": index, "pack": instances[index].pack}
                                  for seat, index in pond.seats.items()}}
    natural_order = list(range(len(instances)))
    if z_order is None:
        z_order = natural_order
    if (type(has_custom_order) is not bool or not isinstance(z_order, list) or
            any(type(index) is not int for index in z_order) or
            sorted(z_order) != natural_order):
        raise ValueError("invalid stacking order")
    has_custom_order = has_custom_order or z_order != natural_order
    if has_custom_order:
        data["stacking"] = {"order": z_order, "packs_sha256": _pack_signature(instances)}
    payload = json.dumps(data, indent=2) + "\n"
    if len(payload.encode("utf-8")) > MAX_SETTINGS_BYTES:
        raise ValueError("settings too large to save safely")
    if pond is not None or has_custom_order:
        # The couch-era writer cannot overwrite this newer habitat snapshot.
        habitat_backup = path.with_name(path.name + ".habitat-scene-backup")
        if habitat_backup.is_file() and not _matches_backup(path, habitat_backup):
            _preserve_recovery_copy(path, habitat_backup)
        _replace_settings(habitat_backup, payload)
    if couch is not None:
        # Prior versions can overwrite their own full-scene backup. Keep a
        # separately named snapshot they do not know about as well.
        couch_backup = path.with_name(path.name + ".couch-scene-backup")
        if couch_backup.is_file() and not _matches_backup(path, couch_backup):
            _preserve_recovery_copy(path, couch_backup)
        _replace_settings(couch_backup, payload)
    if len(rows) > end or couch is not None:
        backup = path.with_name(path.name + ".full-scene-backup")
        if backup.is_file() and not _matches_backup(path, backup):
            _preserve_recovery_copy(path, backup)
        _replace_settings(backup, payload)
    _replace_settings(path, payload)
