"""Local scene persistence; a damaged settings file falls back safely."""
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import tempfile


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


def settings_path():
    root = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CONFIG_HOME")
    return (Path(root) if root else Path.home() / ".config") / "VESTIGIA" / "Deskbound" / "settings.json"


def _read_instance(item):
    if not isinstance(item, dict):
        raise ValueError("instance must be an object")
    result = InstanceSettings(**item)
    if any(v is not None and (type(v) is not int or abs(v) > 1_000_000) for v in (result.x, result.y)):
        raise ValueError("invalid position")
    if any(type(v) is not bool for v in (result.visible, result.topmost, result.click_through)):
        raise ValueError("invalid toggle")
    if any(type(v) not in (float, int) or not math.isfinite(v) for v in (result.scale, result.frequency)):
        raise ValueError("invalid numeric setting")
    if not .25 <= result.scale <= 3 or not 0 <= result.frequency <= 4:
        raise ValueError("setting outside safe range")
    if not isinstance(result.pack, str) or len(result.pack) > 1024:
        raise ValueError("invalid pack")
    return result


def load_settings(path):
    try:
        path = Path(path)
        if path.stat().st_size > 128_000:
            raise ValueError("settings too large")
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema") != 1 or not isinstance(data.get("instances"), list) or not 1 <= len(data["instances"]) <= 20:
            raise ValueError("unsupported settings")
        return [_read_instance(item) for item in data["instances"]]
    except (OSError, ValueError, TypeError, KeyError, AttributeError, json.JSONDecodeError):
        return [InstanceSettings()]


def save_settings(path, instances):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"schema": 1, "instances": [asdict(i) for i in instances]}, indent=2) + "\n"
    fd, temporary = tempfile.mkstemp(prefix=".deskbound-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            output.write(payload)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
