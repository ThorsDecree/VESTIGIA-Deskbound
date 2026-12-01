import stat
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from deskbound.importing import PackImportError, import_pack_zip
from deskbound.packs import load_pack
from deskbound.resources import example_pack_path


def write_pack_zip(path, *, prefix="", extras=()):
    root = example_pack_path()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in root.rglob("*"):
            if item.is_file():
                archive.write(item, f"{prefix}{item.relative_to(root).as_posix()}")
        for name, data in extras:
            if isinstance(name, str) and "\\" in name:
                # ZipInfo normalizes Windows separators on creation; preserve
                # the malicious spelling to exercise the reader instead.
                entry = zipfile.ZipInfo("placeholder")
                entry.filename = entry.orig_filename = name
                name = entry
            archive.writestr(name, data)


class ImportTests(unittest.TestCase):
    def test_imports_root_and_wrapped_packs_without_changing_the_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for prefix in ("", "a-character/"):
                with self.subTest(prefix=prefix):
                    source = root / ("wrapped.zip" if prefix else "root.zip")
                    write_pack_zip(source, prefix=prefix)
                    before = source.read_bytes()
                    installed = import_pack_zip(source, root / "packs")
                    self.assertEqual(source.read_bytes(), before)
                    self.assertEqual(load_pack(installed).id, "org.vestigia.example-pip")
                    self.assertTrue((installed / "sprites" / "stand.png").is_file())
                    self.assertTrue((installed / "LICENSE.md").is_file())

    def test_reimport_creates_a_separate_copy_and_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "friend.zip"
            write_pack_zip(source)
            first = import_pack_zip(source, root / "packs")
            (first / "my-notes.txt").write_text("keep me", encoding="utf-8")
            second = import_pack_zip(source, root / "packs")
            self.assertNotEqual(first, second)
            self.assertEqual((first / "my-notes.txt").read_text(encoding="utf-8"), "keep me")
            self.assertFalse((second / "my-notes.txt").exists())

    def test_rejects_traversal_unsafe_windows_names_and_collisions(self):
        bad_names = ("../escaped.txt", "/absolute.txt", "C:/escaped.txt", "sprites\\evil.png",
                     "sprites/../evil.png", "sprites/CON.txt", "sprites/name. ",
                     "sprites/stand.png:stream", "sprites/Stand.png", "sprites/stand.png/child.txt")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            storage = root / "packs"
            storage.mkdir()
            (storage / "keep.txt").write_text("safe", encoding="utf-8")
            for number, name in enumerate(bad_names):
                with self.subTest(name=name):
                    source = root / f"bad-{number}.zip"
                    write_pack_zip(source, extras=[(name, b"bad")])
                    with self.assertRaises(PackImportError):
                        import_pack_zip(source, storage)
                    self.assertEqual([p.name for p in storage.iterdir()], ["keep.txt"])
                    self.assertFalse((root / "escaped.txt").exists())

    def test_rejects_links_multiple_manifests_and_corrupt_archives(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            storage = root / "packs"
            link = zipfile.ZipInfo("sprites/link.png")
            link.create_system = 3
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            for name, extras in (("link", [(link, b"../../elsewhere")]),
                                 ("two", [("other/manifest.json", b"{}")])):
                with self.subTest(name=name):
                    source = root / (name + ".zip")
                    write_pack_zip(source, extras=extras)
                    with self.assertRaises(PackImportError):
                        import_pack_zip(source, storage)
                    self.assertFalse(storage.exists() and any(storage.iterdir()))
            bad = root / "not-a-pack.zip"
            bad.write_bytes(b"not a ZIP")
            with self.assertRaises(PackImportError):
                import_pack_zip(bad, storage)

    def test_rejects_bounded_extraction_and_cleans_up_after_validation_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "friend.zip"
            write_pack_zip(source)
            storage = root / "packs"
            with patch("deskbound.importing.MAX_UNCOMPRESSED_BYTES", 100):
                with self.assertRaises(PackImportError):
                    import_pack_zip(source, storage)
            self.assertFalse(storage.exists() and any(storage.iterdir()))

            def reject(_pack):
                raise ValueError("cannot decode")

            with self.assertRaises(PackImportError):
                import_pack_zip(source, storage, validate=reject)
            self.assertFalse(storage.exists() and any(storage.iterdir()))

    def test_rejects_excess_members_and_ignores_mac_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "mac.zip"
            write_pack_zip(source, prefix="friend/", extras=[("__MACOSX/friend/._manifest.json", b"metadata")])
            installed = import_pack_zip(source, root / "packs")
            self.assertEqual(load_pack(installed).id, "org.vestigia.example-pip")
            self.assertFalse((installed / "__MACOSX").exists())
            crowded = root / "crowded.zip"
            write_pack_zip(crowded, extras=[(f"extra-{i}.txt", b"") for i in range(300)])
            with self.assertRaises(PackImportError):
                import_pack_zip(crowded, root / "other-packs")

    def test_zip64_locator_is_rejected_before_zipfile_reads_a_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "misleading.zip"
            write_pack_zip(source)
            data = source.read_bytes()
            end = data.rfind(b"PK\x05\x06")
            locator = struct.pack("<4sLQL", b"PK\x06\x07", 0, 0, 1)
            source.write_bytes(data[:end] + locator + data[end:])
            with patch("deskbound.importing.zipfile.ZipFile", side_effect=AssertionError("directory was opened")):
                with self.assertRaises(PackImportError):
                    import_pack_zip(source, root / "packs")

    def test_misleading_end_record_in_comment_is_rejected_before_zipfile_opens(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "misleading-comment.zip"
            write_pack_zip(source)
            # The final signature is malformed, even though an earlier end
            # record has a valid comment length. zipfile would choose the last.
            fake_end = struct.pack("<4s4H2IH", b"PK\x05\x06", 0, 0, 0, 0, 0, 0, 1)
            with zipfile.ZipFile(source, "a") as archive:
                archive.comment = b"comment " + fake_end
            with patch("deskbound.importing.zipfile.ZipFile", side_effect=AssertionError("directory was opened")):
                with self.assertRaises(PackImportError):
                    import_pack_zip(source, root / "packs")

    def test_rejects_executable_extras_and_removes_staging_for_any_error(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "bad.zip"
            write_pack_zip(source, extras=[("extra.exe", b"not part of a pack")])
            with self.assertRaises(PackImportError):
                import_pack_zip(source, root / "packs")
            self.assertFalse((root / "packs").exists() and any((root / "packs").iterdir()))
            write_pack_zip(source)

            class UnexpectedError(Exception):
                pass

            def fail(_pack):
                raise UnexpectedError()

            with self.assertRaises(UnexpectedError):
                import_pack_zip(source, root / "packs", validate=fail)
            self.assertFalse((root / "packs").exists() and any((root / "packs").iterdir()))

    def test_bad_crc_cleans_up_a_partially_extracted_pack(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "corrupt.zip"
            entry = zipfile.ZipInfo("notes.txt")
            entry.compress_type = zipfile.ZIP_STORED
            write_pack_zip(source, extras=[(entry, b"a trusted checksum")])
            with zipfile.ZipFile(source) as archive:
                info = archive.getinfo("notes.txt")
                offset = info.header_offset + 30 + len(info.filename.encode("utf-8")) + len(info.extra)
            data = bytearray(source.read_bytes())
            data[offset] ^= 1
            source.write_bytes(data)
            storage = root / "packs"
            storage.mkdir()
            (storage / "keep.txt").write_text("safe", encoding="utf-8")
            with self.assertRaises(PackImportError):
                import_pack_zip(source, storage)
            self.assertEqual([p.name for p in storage.iterdir()], ["keep.txt"])


if __name__ == "__main__":
    unittest.main()
