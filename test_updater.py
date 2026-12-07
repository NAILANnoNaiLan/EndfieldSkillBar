import io
import os
import tempfile
import unittest
import zipfile

import updater


def make_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


class VersionTest(unittest.TestCase):
    def test_compare(self):
        self.assertTrue(updater.is_newer("v1.18.0", "1.17.0"))
        self.assertTrue(updater.is_newer("1.17.1", "1.17.0"))
        self.assertFalse(updater.is_newer("v1.17.0", "1.17.0"))
        self.assertFalse(updater.is_newer("1.9", "1.17.0"))
        self.assertFalse(updater.is_newer("beta", "1.17.0"))


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.app = os.path.join(self.root, "app")
        os.makedirs(os.path.join(self.app, "data", "assets"))
        os.makedirs(os.path.join(self.root, "runtime"))
        for rel, text in {"app.py": "old", "rotation.py": "old", "data/config.json": "mine",
                          "data/assets/a.png": "img"}.items():
            with open(os.path.join(self.app, *rel.split("/")), "w") as f:
                f.write(text)

    def read(self, *parts):
        with open(os.path.join(*parts)) as f:
            return f.read()

    def test_replaces_code_keeps_data(self):
        blob = make_zip({"app.py": "new", "rotation.py": "new", "updater.py": "new",
                         "data/config.json": "evil", "data/assets/a.png": "evil", "../x.txt": "evil",
                         "_root/EndfieldSkillBar.exe": "exe", "runtime/python.exe": "evil"})
        n = updater.apply_update(blob, self.app)
        self.assertEqual(n, 4)
        self.assertEqual(self.read(self.app, "app.py"), "new")
        self.assertEqual(self.read(self.app, "updater.py"), "new")
        self.assertEqual(self.read(self.app, "data", "config.json"), "mine")
        self.assertEqual(self.read(self.app, "data", "assets", "a.png"), "img")
        self.assertEqual(self.read(self.root, "EndfieldSkillBar.exe"), "exe")
        self.assertFalse(os.path.exists(os.path.join(self.root, "x.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "runtime", "python.exe")))
        updater.cleanup_old(self.app)
        self.assertFalse(any(n.endswith(".old") for n in os.listdir(self.app)))

    def test_rejects_package_without_app(self):
        with self.assertRaises(ValueError):
            updater.apply_update(make_zip({"readme.txt": "x"}), self.app)
        self.assertEqual(self.read(self.app, "app.py"), "old")


if __name__ == "__main__":
    unittest.main()
