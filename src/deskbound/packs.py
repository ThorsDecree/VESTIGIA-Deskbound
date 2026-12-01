"""Declarative, locally loaded character packs with bounded PNG assets."""
from dataclasses import dataclass, field
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import struct

from .behavior import ActivitySpec, BehaviorSpec

MAX_MANIFEST = 128_000
MAX_ASSET = 8 * 1024 * 1024
MAX_DIMENSION = 2048
MAX_SPRITES = 64
MAX_TOTAL_PIXELS = 20_000_000
MAX_TOTAL_BYTES = 32 * 1024 * 1024
MAX_ANIMATIONS = 32
MAX_ANIMATION_FRAMES = 32
MAX_ACTIVITIES = 32
MAX_WARDROBE_SLOTS = 16
MAX_WARDROBE_OPTIONS = 16


class PackError(ValueError):
    pass


@dataclass(frozen=True)
class Sprite:
    name: str
    path: Path
    origin: tuple[int, int]
    width: int
    height: int


@dataclass(frozen=True)
class WardrobeOption:
    label: str
    frames: dict[str, str]


@dataclass(frozen=True)
class WardrobeSlot:
    label: str
    layer: str
    options: dict[str, WardrobeOption]


@dataclass(frozen=True)
class Pack:
    id: str
    version: str
    name: str
    author: str
    license: str
    rig: str
    fallback: str
    sprites: dict[str, Sprite]
    behavior: BehaviorSpec
    root: Path
    pixel_ratio: float
    animations: dict[str, tuple[tuple[str, float], ...]]
    wardrobe: dict[str, WardrobeSlot]
    seating: dict[str, str] = field(default_factory=dict)

    def sprite(self, name):
        return self.sprites.get(name, self.sprites[self.fallback])

    def frame(self, pose, elapsed):
        """Resolve an optional looping visual frame without changing the pose."""
        sprite = self.sprite(pose)
        frames = self.animations.get(sprite.name)
        if not frames:
            return sprite
        # Integer nanoseconds avoid float subtraction drifting across frame edges.
        durations = [round(duration * 1_000_000_000) for _, duration in frames]
        offset = round(max(0.0, elapsed) * 1_000_000_000) % sum(durations)
        for (name, _), duration in zip(frames, durations):
            if offset < duration:
                return self.sprites[name]
            offset -= duration
        return self.sprites[frames[-1][0]]


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PackError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _text(value, label, max_length=128):
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise PackError(f"invalid {label}")
    return value


def _positive(value, label, maximum):
    if type(value) not in (int, float) or not 0 < value <= maximum:
        raise PackError(f"invalid {label}")
    return float(value)


def _asset(root, filename):
    filename = _text(filename, "sprite path", 512)
    posix = PurePosixPath(filename)
    if "\\" in filename or posix.is_absolute() or PureWindowsPath(filename).is_absolute() or PureWindowsPath(filename).drive or any(p in ("..", ".") for p in posix.parts):
        raise PackError("sprite path must be relative and contained")
    current = root
    for part in posix.parts:
        current = current / part
        if current.is_symlink():
            raise PackError("symlinked assets are not supported")
    try:
        resolved = current.resolve(strict=True)
        resolved.relative_to(root)
        if not resolved.is_file() or resolved.suffix.lower() != ".png" or resolved.stat().st_size > MAX_ASSET:
            raise PackError("asset must be a bounded PNG file")
        with resolved.open("rb") as stream:
            header = stream.read(24)
        if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[8:16] != b"\x00\x00\x00\rIHDR":
            raise PackError("invalid PNG header")
        width, height = struct.unpack(">II", header[16:24])
        if not (1 <= width <= MAX_DIMENSION and 1 <= height <= MAX_DIMENSION):
            raise PackError("PNG dimensions exceed limits")
        return resolved, width, height
    except (OSError, ValueError) as exc:
        if isinstance(exc, PackError):
            raise
        raise PackError("unreadable or outside pack asset") from exc


def load_pack(directory):
    try:
        root = Path(directory).resolve(strict=True)
        path = root / "manifest.json"
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_MANIFEST:
            raise PackError("manifest missing or too large")
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
        if not isinstance(data, dict) or data.get("schema") != "deskbound.character/v1":
            raise PackError("unsupported pack schema")
        if data.get("dependencies", []) != []:
            raise PackError("pack dependencies are not supported in v1")
        compatibility = data.get("compatibility", {})
        if not isinstance(compatibility, dict) or any(
            key not in {"engine", "rig"} for key in compatibility
        ) or compatibility.get("engine", "deskbound.engine/v1") != "deskbound.engine/v1" or compatibility.get("rig", "full-sprite/v1") != "full-sprite/v1":
            raise PackError("unsupported compatibility requirements")
        pack_id = _text(data.get("id"), "pack id")
        version = _text(data.get("version"), "version")
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", pack_id) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise PackError("invalid pack id or version")
        name = _text(data.get("name"), "name")
        author = _text(data.get("author"), "author")
        license_id = _text(data.get("license"), "license")
        rig = _text(data.get("rig"), "rig")
        if rig != "full-sprite/v1":
            raise PackError("unsupported rig")
        pixel_ratio = _positive(data.get("pixel_ratio", 1), "pixel ratio", 16)
        if pixel_ratio < 1:
            raise PackError("pixel ratio must be at least 1")
        raw_sprites = data.get("sprites")
        if not isinstance(raw_sprites, dict) or not 1 <= len(raw_sprites) <= MAX_SPRITES:
            raise PackError("invalid sprite list")
        sprites = {}
        total_pixels = total_bytes = 0
        for key, item in raw_sprites.items():
            _text(key, "sprite name", 64)
            if not isinstance(item, dict):
                raise PackError("invalid sprite")
            origin = item.get("origin")
            if not isinstance(origin, list) or len(origin) != 2 or any(type(v) is not int or abs(v) > 4096 for v in origin):
                raise PackError("invalid registration origin")
            asset, width, height = _asset(root, item.get("file"))
            total_pixels += width * height
            total_bytes += asset.stat().st_size
            if total_pixels > MAX_TOTAL_PIXELS or total_bytes > MAX_TOTAL_BYTES:
                raise PackError("pack assets exceed total size limits")
            sprites[key] = Sprite(key, asset, tuple(origin), width, height)
        fallback = data.get("fallback")
        if fallback not in sprites:
            raise PackError("missing fallback")
        behavior = data.get("behavior")
        if not isinstance(behavior, dict):
            raise PackError("missing behavior")
        click = behavior.get("click")
        idle = behavior.get("idle", [])
        if not isinstance(click, list) or not 1 <= len(click) <= 12 or not isinstance(idle, list) or len(idle) > 32:
            raise PackError("invalid behavior lists")
        def reference(value):
            if not isinstance(value, str) or value not in sprites:
                raise PackError("behavior refers to missing sprite")
            return value
        idle_rules = []
        for item in idle:
            if not isinstance(item, dict):
                raise PackError("invalid idle rule")
            idle_rules.append((reference(item.get("sprite")), _positive(item.get("weight"), "weight", 1000), _positive(item.get("duration"), "duration", 3600)))
        raw_activities = behavior.get("activities", {})
        if not isinstance(raw_activities, dict) or len(raw_activities) > MAX_ACTIVITIES:
            raise PackError("invalid activities")
        activities = {}
        for activity_id, item in raw_activities.items():
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", activity_id):
                raise PackError("invalid activity id")
            if not isinstance(item, dict) or set(item) != {"label", "sprite", "duration"}:
                raise PackError("invalid activity")
            label = _text(item["label"], "activity label", 64)
            if not label.isprintable():
                raise PackError("invalid activity label")
            activities[activity_id] = ActivitySpec(label, reference(item["sprite"]),
                                                   _positive(item["duration"], "activity duration", 3600))
        spec = BehaviorSpec(default=fallback, click=tuple(reference(x) for x in click),
                            drag=reference(behavior.get("drag")), drop=reference(behavior.get("drop")),
                            hover=reference(behavior["hover"]) if behavior.get("hover") is not None else None,
                            idle=tuple(idle_rules), idle_after=_positive(behavior.get("idle_after", 30), "idle interval", 86400),
                            reaction_seconds=_positive(behavior.get("reaction_seconds", 1.2), "reaction duration", 60),
                            activities=activities)
        raw_animations = data.get("animations", {})
        if not isinstance(raw_animations, dict) or len(raw_animations) > MAX_ANIMATIONS:
            raise PackError("invalid animations")
        animations = {}
        for pose, frames in raw_animations.items():
            if pose not in sprites or not isinstance(frames, list) or not 1 <= len(frames) <= MAX_ANIMATION_FRAMES:
                raise PackError("invalid animated pose or frame list")
            sequence = []
            for item in frames:
                if not isinstance(item, dict) or set(item) != {"sprite", "duration"}:
                    raise PackError("invalid animation frame")
                frame = item["sprite"]
                if not isinstance(frame, str) or frame not in sprites:
                    raise PackError("animation refers to missing sprite")
                duration = _positive(item["duration"], "frame duration", 60)
                if duration < 0.2:
                    raise PackError("frame duration is too short")
                sequence.append((frame, duration))
            animations[pose] = tuple(sequence)
        raw_wardrobe = data.get("wardrobe", {})
        if not isinstance(raw_wardrobe, dict) or len(raw_wardrobe) > MAX_WARDROBE_SLOTS:
            raise PackError("invalid wardrobe")
        wardrobe = {}
        for slot_id, slot in raw_wardrobe.items():
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", slot_id):
                raise PackError("invalid wardrobe slot id")
            if not isinstance(slot, dict) or set(slot) != {"label", "layer", "options"}:
                raise PackError("invalid wardrobe slot")
            label = _text(slot["label"], "wardrobe label", 64)
            if not label.isprintable() or slot["layer"] not in ("behind", "front"):
                raise PackError("invalid wardrobe label or layer")
            raw_options = slot["options"]
            if not isinstance(raw_options, dict) or not 1 <= len(raw_options) <= MAX_WARDROBE_OPTIONS:
                raise PackError("invalid wardrobe options")
            options = {}
            for option_id, option in raw_options.items():
                if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", option_id):
                    raise PackError("invalid wardrobe option id")
                if not isinstance(option, dict) or set(option) != {"label", "frames"}:
                    raise PackError("invalid wardrobe option")
                option_label = _text(option["label"], "wardrobe option label", 64)
                frames = option["frames"]
                if not option_label.isprintable() or not isinstance(frames, dict) or not 1 <= len(frames) <= MAX_SPRITES:
                    raise PackError("invalid wardrobe option label or frames")
                for frame, layer_name in frames.items():
                    if frame not in sprites or not isinstance(layer_name, str) or layer_name not in sprites:
                        raise PackError("wardrobe refers to a missing sprite")
                    base, overlay = sprites[frame], sprites[layer_name]
                    x = base.origin[0] - overlay.origin[0]
                    y = base.origin[1] - overlay.origin[1]
                    if x < 0 or y < 0 or x + overlay.width > base.width or y + overlay.height > base.height:
                        raise PackError("wardrobe frame must fit within its base canvas")
                options[option_id] = WardrobeOption(option_label, dict(frames))
            wardrobe[slot_id] = WardrobeSlot(label, slot["layer"], options)
        seating = data.get("seating", {})
        if (not isinstance(seating, dict) or any(key not in ("sit", "perch") for key in seating) or
                any(not isinstance(value, str) or value not in sprites for value in seating.values())):
            raise PackError("invalid seating poses")
        return Pack(pack_id, version, name, author, license_id, rig, fallback, sprites, spec, root, pixel_ratio, animations, wardrobe, dict(seating))
    except PackError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
        raise PackError(f"invalid character pack: {exc}") from exc
