"""Local scene persistence; a damaged settings file falls back safely."""
from dataclasses import asdict, dataclass, field
import json
import math
import os
import re
from pathlib import Path
import tempfile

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


def load_settings(path):
    try:
        path = Path(path)
        if path.stat().st_size > MAX_SETTINGS_BYTES:
            raise ValueError("settings too large")
        data = json.loads(path.read_text(encoding="utf-8"))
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
    except (OSError, ValueError, TypeError, KeyError, AttributeError, json.JSONDecodeError):
        return [InstanceSettings()]


def _replace_settings(path, payload):
    fd, temporary = tempfile.mkstemp(prefix=".deskbound-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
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


def save_settings(path, instances):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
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
    payload = json.dumps(data, indent=2) + "\n"
    if len(rows) > end:
        backup = path.with_name(path.name + ".full-scene-backup")
        if backup.is_file() and not _matches_backup(path, backup):
            _preserve_recovery_copy(path, backup)
        _replace_settings(backup, payload)
    _replace_settings(path, payload)
