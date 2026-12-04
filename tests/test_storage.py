# tests/test_storage.py
import io
import tempfile
import unittest
from pathlib import Path

from driftbox.storage import Storage, kind_of, safe_name


class SafeNameTests(unittest.TestCase):
    def test_strips_paths_and_bad_characters(self):
        self.assertEqual(safe_name("../../etc/passwd"), "passwd")
        self.assertEqual(safe_name("C:\\Users\\me\\a:b?.txt"), "a_b_.txt")

    def test_reserved_and_empty_names(self):
        self.assertEqual(safe_name("CON.txt"), "_CON.txt")
        self.assertEqual(safe_name("..."), "file")

    def test_keeps_unicode_and_extension_when_truncating(self):
        self.assertEqual(safe_name("سلام دنیا.txt"), "سلام دنیا.txt")
        self.assertTrue(safe_name("a" * 400 + ".png").endswith(".png"))
        self.assertLessEqual(len(safe_name("a" * 400 + ".png")), 150)


class KindTests(unittest.TestCase):
    def test_kinds(self):
        for name, kind in {
            "a.heic": "image", "a.JPG": "image", "a.mov": "video", "a.mp3": "audio",
            "a.pdf": "pdf", "a.md": "text", "a.docx": "document", "a.zip": "archive", "a.xyz": "other"
        }.items():
            self.assertEqual(kind_of(name), kind, name)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store = Storage(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def save(self, name, data=b"hello"):
        return self.store.save_stream(name, io.BytesIO(data), len(data))

    def test_duplicates_get_a_counter(self):
        self.assertEqual(self.save("a.txt"), "a.txt")
        self.assertEqual(self.save("a.txt"), "a (1).txt")
        self.assertEqual(self.save("a.txt"), "a (2).txt")

    def test_original_extension_is_preserved(self):
        self.assertEqual(self.save("IMG_0001.HEIC"), "IMG_0001.HEIC")

    def test_interrupted_upload_leaves_nothing_behind(self):
        with self.assertRaises(ConnectionError):
            self.store.save_stream("x.bin", io.BytesIO(b"abc"), 10)
        self.assertEqual(list(Path(self._tmp.name).iterdir()), [])

    def test_resolve_rejects_traversal_and_hidden_files(self):
        self.save("ok.txt")
        self.assertIsNotNone(self.store.resolve("ok.txt"))
        for bad in ("../ok.txt", "..\\ok.txt", ".hidden", "", "a/b"):
            self.assertIsNone(self.store.resolve(bad), bad)

    def test_list_and_delete(self):
        self.save("a.txt")
        (Path(self._tmp.name) / ".partial.part").write_bytes(b"x")
        self.assertEqual([f["name"] for f in self.store.list()], ["a.txt"])
        self.assertTrue(self.store.delete("a.txt"))
        self.assertFalse(self.store.delete("a.txt"))


if __name__ == "__main__":
    unittest.main()