"""Tests for user data export/import."""
import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from src import user_data_transfer as udt


def fingerprint(root, rel):
    base = root / rel
    if not base.is_dir():
        return {}
    return {p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(base.rglob('*')) if p.is_file()}


class UserDataTransferTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.working = Path(self._tmp.name) / 'working'
        self.working.mkdir()
        (self.working / 'configs').mkdir()
        (self.working / 'configs' / 'MultiAccountConfig.json').write_text(
            '{"accounts": []}', encoding='utf-8')
        (self.working / 'cache' / 'playwright').mkdir(parents=True)
        (self.working / 'cache' / 'playwright' / '.okww_account').write_text('{}', encoding='utf-8')
        (self.working / 'logs').mkdir()
        (self.working / 'logs' / 'ok-script.log').write_text('log', encoding='utf-8')

    def tearDown(self):
        self._tmp.cleanup()

    def test_round_trip(self):
        before = {rel: fingerprint(self.working, rel) for rel in udt.COPY_DIRS}
        archive = self.working.parent / 'export.zip'
        result = udt.export_config(self.working, archive)
        self.assertGreater(result['files'], 0)
        self.assertIn('configs', result['dirs'])
        self.assertIn('cache/playwright', result['dirs'])
        for rel in udt.COPY_DIRS:
            shutil_rmtree(self.working / rel)
        udt.import_config(self.working, archive)
        self.assertEqual(before, {rel: fingerprint(self.working, rel) for rel in udt.COPY_DIRS})

    def test_backup_before_import(self):
        archive = self.working.parent / 'export.zip'
        udt.export_config(self.working, archive)
        result = udt.import_config(self.working, archive)
        self.assertTrue((Path(result['backup']) / 'configs').is_dir())

    def test_logs_not_exported(self):
        archive = self.working.parent / 'export.zip'
        udt.export_config(self.working, archive)
        with zipfile.ZipFile(archive) as zf:
            self.assertFalse(any('logs' in n for n in zf.namelist()))

    def test_rejects_non_export_zip(self):
        archive = self.working.parent / 'random.zip'
        with zipfile.ZipFile(archive, 'w') as zf:
            zf.writestr('foo.txt', 'bar')
        with self.assertRaises(ValueError):
            udt.inspect_archive(archive)

    def test_path_traversal_ignored(self):
        archive = self.working.parent / 'evil.zip'
        with zipfile.ZipFile(archive, 'w') as zf:
            zf.writestr(udt.MANIFEST_NAME, '{"version":1,"dirs":["configs"]}')
            zf.writestr('../escaped.txt', 'bad')
        udt.import_config(self.working, archive)
        self.assertFalse((self.working.parent / 'escaped.txt').exists())


def shutil_rmtree(path):
    import shutil
    shutil.rmtree(path)


if __name__ == '__main__':
    unittest.main()
