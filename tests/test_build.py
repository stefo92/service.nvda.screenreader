import os
import shutil
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import build


class BuildTest(unittest.TestCase):
    """Works on a small made-up project, so it does not depend on the state of the real one."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        for name in build.REQUIRED:
            self.write(build.ADDON_ID + '/' + name, '<settings/>' if name.endswith('.xml') else '')
        self.addon_xml()
        for name in build.INSTALLER:
            self.write('installer/' + name)

    def write(self, name, text=''):
        path = os.path.join(self.root, *name.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

    def addon_xml(self, addon_id=build.ADDON_ID, version='1.2.3'):
        self.write(build.ADDON_ID + '/addon.xml', '<addon id="%s" name="n" version="%s" provider-name="p">'
                   '<extension point="xbmc.service" library="service.py"/></addon>' % (addon_id, version))

    def assertProblem(self, text):
        with self.assertRaises(build.BuildError) as caught:
            build.build(self.root)
        self.assertIn(text, str(caught.exception))
        self.assertFalse(os.path.exists(os.path.join(self.root, 'dist')))

    def test_packages(self):
        for name in ('resources/lib/__pycache__/main.cpython-38.pyc', 'resources/lib/x.pyc', 'resources/a.tmp', '.git/config'):
            self.write(build.ADDON_ID + '/' + name)
        for name in ('README.md', 'ARCHITECTURE.md', 'notes.txt'):
            self.write('docs/' + name)
        paths = build.build(self.root)
        self.assertEqual([os.path.basename(p) for p in paths],
                         ['service.nvda.screenreader-1.2.3.zip', 'NVDA-Kodi-1.2.3-installer.zip'])
        addon = sorted(build.ADDON_ID + '/' + n for n in build.REQUIRED)
        with zipfile.ZipFile(paths[0]) as archive:
            self.assertEqual(archive.namelist(), addon)
        with zipfile.ZipFile(paths[1]) as archive:
            self.assertEqual(archive.namelist(), sorted(addon + list(build.INSTALLER) + ['docs/README.md']))
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, 'dist'))), sorted(map(os.path.basename, paths)))

    def test_same_input_same_bytes(self):
        def packages():
            content = []
            for path in build.build(self.root):
                with open(path, 'rb') as f:
                    content.append(f.read())
            return content
        first = packages()
        os.utime(os.path.join(self.root, build.ADDON_ID, 'service.py'), (1e9, 1e9))
        self.assertEqual(first, packages())

    def test_missing_file(self):
        os.remove(os.path.join(self.root, build.ADDON_ID, 'resources', 'settings.xml'))
        self.assertProblem('missing: resources/settings.xml')

    def test_newer_python_syntax(self):
        self.write(build.ADDON_ID + '/resources/lib/new.py', 'match x:\n    case 1:\n        pass\n')
        self.assertProblem('resources/lib/new.py')

    def test_wrong_addon_xml(self):
        self.addon_xml(addon_id='other')
        self.assertProblem('the id must be')
        self.addon_xml(version='one')
        self.assertProblem('invalid version')
        self.write(build.ADDON_ID + '/addon.xml', '<addon')
        self.assertProblem('addon.xml: ')

    def test_strings_check(self):
        self.write('tools/make_strings.py', 'import sys\nprint("stale po")\nsys.exit("--check" in sys.argv)')
        self.assertProblem('stale po')
        self.write('tools/make_strings.py', '')
        self.assertEqual(len(build.build(self.root)), 2)


class InstallerFilesTest(unittest.TestCase):
    def read(self, name):
        with open(os.path.join(ROOT, 'installer', name), 'rb') as f:
            return f.read()

    def test_encodings(self):
        script = self.read('Install.ps1')
        self.assertTrue(script.startswith(b'\xef\xbb\xbf'))  # PowerShell 5.1 needs the BOM to read accents
        script.decode('utf-8')
        for name in ('Installa.cmd', 'Disinstalla.cmd'):
            data = self.read(name)
            data.decode('ascii')
            self.assertEqual(data.count(b'\n'), data.count(b'\r\n'))


if __name__ == '__main__':
    unittest.main()
