"""Install one bounded, declarative character pack from a ZIP archive."""
import os
import re
import shutil
import stat
import struct
import tempfile
import unicodedata
import zipfile
import zlib
from pathlib import Path

from .packs import MAX_ASSET, MAX_MANIFEST, PackError, load_pack


MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 48 * 1024 * 1024
MAX_DOCUMENT_BYTES = 1024 * 1024
MAX_MEMBERS = 256
MAX_CENTRAL_DIRECTORY = 256 * 1024
MAX_PATH_CHARS = 512
CHUNK_BYTES = 64 * 1024
_SAFE_SUFFIXES = {".png", ".json", ".md", ".txt"}
_SAFE_BASENAMES = {"license", "copying", "notice", "readme", "sha256sums", "authors"}
_WINDOWS_RESERVED = re.compile(r"^(?:con|prn|aux|nul|conin\$|conout\$|com[1-9¹²³]|lpt[1-9¹²³])$", re.I)


class PackImportError(PackError):
    """A ZIP could not be safely installed as one character pack."""


def _check_archive_directory(source):
    # ZipFile reads the central directory during construction. Bound its size
    # first so a small file with a huge number of entries cannot exhaust RAM.
    size = os.fstat(source.fileno()).st_size
    if size > MAX_ARCHIVE_BYTES:
        raise PackImportError("ZIP is too large")
    source.seek(max(0, size - (65535 + 22)))
    tail = source.read()
    # Match the record that zipfile itself will choose: the last signature,
    # not an earlier valid-looking record hidden before a misleading comment.
    position = tail.rfind(b"PK\x05\x06")
    if position < 0 or position + 22 > len(tail):
        raise PackImportError("not a complete ZIP archive")
    fields = struct.unpack_from("<4s4H2IH", tail, position)
    _, disk, directory_disk, disk_entries, entries, directory_size, directory_offset, comment = fields
    if position + 22 + comment != len(tail):
        raise PackImportError("not a complete ZIP archive")
    if disk or directory_disk or disk_entries != entries:
        raise PackImportError("split ZIP archives are not supported")
    if entries == 0xffff or directory_size == 0xffffffff or directory_offset == 0xffffffff:
        raise PackImportError("ZIP64 archives are not supported; use a standard ZIP")
    end_offset = size - len(tail) + position
    if end_offset >= 20:
        source.seek(end_offset - 20)
        if source.read(4) == b"PK\x06\x07":
            raise PackImportError("ZIP64 archives are not supported; use a standard ZIP")
    if entries > MAX_MEMBERS or directory_size > MAX_CENTRAL_DIRECTORY:
        raise PackImportError("ZIP contains too many entries or too much directory data")
    source.seek(0)


def _parts(info):
    name = info.orig_filename
    if (not name or len(name) > MAX_PATH_CHARS or "\x00" in name or "\\" in name or
            name.startswith("/") or not name.isprintable()):
        raise PackImportError("ZIP contains an unsafe path")
    parts = name.removesuffix("/").split("/")
    for part in parts:
        windows_stem = part.split(".", 1)[0].rstrip(" .")
        if (part in ("", ".", "..") or part.endswith((" ", ".")) or
                any(char in part for char in '<>:"|?*') or _WINDOWS_RESERVED.fullmatch(windows_stem)):
            raise PackImportError("ZIP contains an unsafe path")
    return tuple(parts)


def _plan(archive):
    infos = archive.infolist()
    if not infos or len(infos) > MAX_MEMBERS:
        raise PackImportError("ZIP must contain one bounded character pack")
    entries, files, directories, explicit = [], set(), set(), set()
    total = 0
    for info in infos:
        parts = _parts(info)
        key = tuple(unicodedata.normalize("NFC", p).casefold() for p in parts)
        if key in explicit:
            raise PackImportError("ZIP contains duplicate paths")
        explicit.add(key)
        if info.flag_bits & 1:
            raise PackImportError("encrypted ZIP files are not supported")
        if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise PackImportError("ZIP compression must be stored or deflated")
        mode = stat.S_IFMT(info.external_attr >> 16) if info.create_system == 3 else 0
        if (mode not in (0, stat.S_IFREG, stat.S_IFDIR) or
                (mode == stat.S_IFDIR and not info.is_dir()) or
                (mode == stat.S_IFREG and info.is_dir())):
            raise PackImportError("ZIP links and special files are not supported")
        for depth in range(1, len(key)):
            parent = key[:depth]
            if parent in files:
                raise PackImportError("ZIP file and folder paths conflict")
            directories.add(parent)
        if info.is_dir():
            if key in files:
                raise PackImportError("ZIP file and folder paths conflict")
            directories.add(key)
        else:
            if key in directories:
                raise PackImportError("ZIP file and folder paths conflict")
            files.add(key)
            if info.file_size < 0 or info.compress_size < 0:
                raise PackImportError("ZIP contains an invalid file size")
            total += info.file_size
            if total > MAX_UNCOMPRESSED_BYTES:
                raise PackImportError("ZIP expands beyond the pack size limit")
        # Mac Finder metadata is not part of the character pack.
        if parts[0] == "__MACOSX" or parts[-1] == ".DS_Store":
            continue
        entries.append((info, parts))

    manifests = [parts for info, parts in entries if not info.is_dir() and parts[-1] == "manifest.json"]
    if len(manifests) != 1 or len(manifests[0]) not in (1, 2):
        raise PackImportError("ZIP must contain one manifest.json at its root or inside one folder")
    prefix = manifests[0][:-1]
    planned = []
    for info, parts in entries:
        if prefix and parts[:len(prefix)] != prefix:
            # Some archive tools place a readme alongside the single pack folder.
            if len(parts) == 1 and not info.is_dir() and _safe_document(parts[-1]):
                continue
            raise PackImportError("ZIP must contain only one character pack")
        relative = parts[len(prefix):]
        if not relative or info.is_dir():
            continue
        name = relative[-1]
        suffix = Path(name).suffix.lower()
        if suffix not in _SAFE_SUFFIXES and name.casefold() not in _SAFE_BASENAMES:
            raise PackImportError("ZIP contains an unsupported file type")
        limit = MAX_ASSET if suffix == ".png" else MAX_DOCUMENT_BYTES
        if relative == ("manifest.json",):
            limit = MAX_MANIFEST
        if info.file_size > limit:
            raise PackImportError("a file in the ZIP exceeds the pack size limit")
        planned.append((info, relative))
    return planned


def _safe_document(name):
    return Path(name).suffix.lower() in {".md", ".txt"} or name.casefold() in _SAFE_BASENAMES


def import_pack_zip(source_path, storage_path, *, validate=None):
    """Install one new pack without modifying the ZIP or overwriting another pack.

    Optional ``validate(pack)`` runs before the new directory is returned. GUI
    callers use it to decode the declared PNGs before activating a character.
    """
    source_path, storage_path = Path(source_path), Path(storage_path)
    created = None
    installed = False
    try:
        if not source_path.is_file():
            raise PackImportError("ZIP is not a regular file")
        with source_path.open("rb") as source:
            _check_archive_directory(source)
            with zipfile.ZipFile(source) as archive:
                planned = _plan(archive)
                storage_path.mkdir(parents=True, exist_ok=True)
                slug = re.sub(r"[^A-Za-z0-9_-]+", "-", source_path.stem).strip("-_")[:48] or "character"
                created = Path(tempfile.mkdtemp(prefix=slug + "-", dir=storage_path))
                if len(str(created.resolve())) > 1024:
                    raise PackImportError("the imported pack path is too long")
                for info, parts in planned:
                    target = created.joinpath(*parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    written = 0
                    with archive.open(info) as member, target.open("xb") as output:
                        while True:
                            chunk = member.read(CHUNK_BYTES)
                            if not chunk:
                                break
                            written += len(chunk)
                            if written > info.file_size:
                                raise PackImportError("ZIP member exceeds its declared size")
                            output.write(chunk)
                    if written != info.file_size:
                        raise PackImportError("ZIP member is incomplete")
                pack = load_pack(created)
                if validate is not None:
                    validate(pack)
                installed = True
                return created
    except PackImportError:
        raise
    except (OSError, ValueError, EOFError, RuntimeError, NotImplementedError,
            zipfile.BadZipFile, zlib.error) as exc:
        raise PackImportError(f"Could not import the character pack: {exc}") from exc
    finally:
        if created is not None and not installed:
            shutil.rmtree(created, ignore_errors=True)
