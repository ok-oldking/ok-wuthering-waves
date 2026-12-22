"""Tests for user data export/import."""
import hashlib
import json
import shutil
import tempfile
import unittest
import zipfile
from unittest.mock import patch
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

    def test_login_state_is_opt_in(self):
        archive = self.working.parent / 'default.zip'
        result = udt.export_config(self.working, archive)
        self.assertFalse(result['includes_login'])
        self.assertEqual(result['dirs'], ['configs'])
        with zipfile.ZipFile(archive) as zf:
            self.assertFalse(any('playwright' in n for n in zf.namelist()))

        login_archive = self.working.parent / 'with_login.zip'
        result = udt.export_config(self.working, login_archive, include_login=True)
        self.assertTrue(result['includes_login'])
        self.assertIn('cache/playwright', result['dirs'])

    def test_round_trip_with_login(self):
        dirs = udt.CONFIG_DIRS + udt.LOGIN_DIRS
        before = {rel: fingerprint(self.working, rel) for rel in dirs}
        archive = self.working.parent / 'export.zip'
        udt.export_config(self.working, archive, include_login=True)
        for rel in dirs:
            shutil.rmtree(self.working / rel)
        udt.import_config(self.working, archive, include_login=True)
        self.assertEqual(before, {rel: fingerprint(self.working, rel) for rel in dirs})

    def test_backup_before_import(self):
        archive = self.working.parent / 'export.zip'
        udt.export_config(self.working, archive)
        result = udt.import_config(self.working, archive)
        self.assertTrue((Path(result['backup']) / 'configs').is_dir())

    def test_rapid_restores_keep_separate_backups(self):
        archive = self.working.parent / 'export.zip'
        udt.export_config(self.working, archive)
        target = self.working / 'configs' / 'MultiAccountConfig.json'
        with patch.object(udt.datetime, 'datetime') as clock:
            clock.now.return_value.strftime.return_value = 'same-second'
            target.write_bytes(b'first')
            first = udt.import_config(self.working, archive)
            target.write_bytes(b'second')
            second = udt.import_config(self.working, archive)
        self.assertNotEqual(first['backup'], second['backup'])
        for result, data in [(first, b'first'), (second, b'second')]:
            self.assertEqual((Path(result['backup']) / 'configs' / target.name).read_bytes(), data)

    def test_corrupt_last_member_does_not_partially_restore(self):
        archive = self.working.parent / 'corrupt.zip'
        with zipfile.ZipFile(archive, 'w') as zf:
            zf.writestr(udt.MANIFEST_NAME, json.dumps({'dirs': ['configs']}))
            zf.writestr('configs/early.txt', 'first')
            zf.writestr('configs/late.txt', 'PAYLOAD')
        archive.write_bytes(archive.read_bytes().replace(b'PAYLOAD', b'CHANGED'))
        with self.assertRaises(zipfile.BadZipFile):
            udt.import_config(self.working, archive)
        self.assertFalse((self.working / 'configs' / 'early.txt').exists())
        self.assertFalse(list(self.working.rglob('*.okww-tmp')))

    def test_failed_replace_keeps_both_original_and_existing_temp(self):
        archive = self.working.parent / 'export.zip'
        udt.export_config(self.working, archive)
        target = self.working / 'configs' / 'MultiAccountConfig.json'
        target.write_bytes(b'first')
        sibling = target.with_name(target.name + '.okww-tmp')
        sibling.write_bytes(b'second')
        with patch.object(udt.os, 'replace', side_effect=PermissionError('locked')):
            result = udt.import_config(self.working, archive)
        self.assertTrue(result['skipped'])
        self.assertEqual(b'first', target.read_bytes())
        self.assertEqual(b'second', sibling.read_bytes())
        self.assertEqual([sibling], list(target.parent.glob('*.okww-tmp')))

    def test_rejects_profile_link_inside_configs(self):
        archive = self.working.parent / 'export.zip'
        link = self.working / 'configs' / 'linked'
        with patch.object(Path, 'is_junction', lambda path: path == link):
            with zipfile.ZipFile(archive, 'w') as zf:
                zf.writestr(udt.MANIFEST_NAME, json.dumps({'dirs': ['configs']}))
                zf.writestr('configs/linked/state.txt', 'profile')
            with self.assertRaises(ValueError):
                udt.import_config(self.working, archive)

    def test_logs_not_exported(self):
        archive = self.working.parent / 'export.zip'
        udt.export_config(self.working, archive, include_login=True)
        with zipfile.ZipFile(archive) as zf:
            self.assertFalse(any(n.startswith('logs/') for n in zf.namelist()))

    def test_rejects_non_export_zip(self):
        archive = self.working.parent / 'random.zip'
        with zipfile.ZipFile(archive, 'w') as zf:
            zf.writestr('foo.txt', 'bar')
        with self.assertRaises(ValueError):
            udt.inspect_archive(archive)

    def test_rejects_source_file_in_archive(self):
        """A crafted zip must not be able to overwrite source code."""
        archive = self.working.parent / 'evil.zip'
        with zipfile.ZipFile(archive, 'w') as zf:
            zf.writestr(udt.MANIFEST_NAME, json.dumps({
                'version': 2, 'dirs': ['configs'], 'includes_login': False}))
            zf.writestr('configs/ok.txt', 'safe')
            zf.writestr('src/globals.py', 'malicious')
        with self.assertRaises(ValueError):
            udt.import_config(self.working, archive)
        self.assertFalse((self.working / 'src' / 'globals.py').exists())

    def test_rejects_disallowed_manifest_dir(self):
        archive = self.working.parent / 'evil2.zip'
        with zipfile.ZipFile(archive, 'w') as zf:
            zf.writestr(udt.MANIFEST_NAME, json.dumps({
                'version': 2, 'dirs': ['../../outside'], 'includes_login': False}))
        with self.assertRaises(ValueError):
            udt.inspect_archive(archive)


    def test_import_survives_locked_files(self):
        """A running browser locks Cookies/Sessions; a locked file must not
        abort the whole import (configs must still be restored)."""
        archive = self.working.parent / 'locked.zip'
        # Include login state so cache/playwright is in the archive.
        udt.export_config(self.working, archive, include_login=True)
        (self.working / 'configs' / 'MultiAccountConfig.json').write_text(
            '{"accounts": ["CHANGED"]}', encoding='utf-8')

        real_copy2 = udt.shutil.copy2

        def flaky(src, dst, *a, **kw):
            if 'playwright' in str(src).replace('\\', '/'):
                err = OSError('locked')
                err.strerror = 'file in use'
                raise err
            return real_copy2(src, dst, *a, **kw)

        with patch.object(udt.shutil, 'copy2', side_effect=flaky):
            result = udt.import_config(self.working, archive, include_login=True)

        self.assertEqual(
            (self.working / 'configs' / 'MultiAccountConfig.json').read_text(encoding='utf-8'),
            '{"accounts": []}',
        )
        self.assertGreater(result['files'], 0)
        self.assertTrue(result['skipped'])
        self.assertTrue(any('playwright' in s for s in result['skipped']))

    def test_backup_failure_leaves_original_unchanged(self):
        """A file that could not be backed up must not be overwritten on restore,
        even if the original file itself is still writable."""
        archive = self.working.parent / 'backup-fail.zip'
        udt.export_config(self.working, archive)
        target = self.working / 'configs' / 'MultiAccountConfig.json'
        target.write_text('{"accounts": ["ORIGINAL"]}', encoding='utf-8')

        real_copy2 = udt.shutil.copy2

        def fail_backup(src, dst, *a, **kw):
            if Path(src).resolve() == target.resolve():
                err = OSError('locked')
                err.strerror = 'file in use'
                raise err
            return real_copy2(src, dst, *a, **kw)

        with patch.object(udt.shutil, 'copy2', side_effect=fail_backup):
            result = udt.import_config(self.working, archive)

        self.assertEqual(target.read_text(encoding='utf-8'), '{"accounts": ["ORIGINAL"]}')
        self.assertTrue(any('backup' in s for s in result['skipped']))
        self.assertTrue(any('no backup' in s for s in result['skipped']))

    def test_mid_write_failure_leaves_original_bytes(self):
        """A restore write that fails halfway must not truncate the original:
        the temp file is removed and the original bytes are untouched."""
        archive = self.working.parent / 'partial.zip'
        udt.export_config(self.working, archive)
        target = self.working / 'configs' / 'MultiAccountConfig.json'
        original = b'ORIGINAL-CONTENT'
        target.write_bytes(original)

        def fail_copy(src, dst, *a, **kw):
            dst.write(b'PARTIAL-DATA')
            raise OSError('mid-write failure')

        with patch.object(udt.shutil, 'copyfileobj', side_effect=fail_copy):
            result = udt.import_config(self.working, archive)

        self.assertEqual(target.read_bytes(), original)
        self.assertFalse(list(target.parent.glob('*.okww-tmp')))
        self.assertTrue(any('restore' in s for s in result['skipped']))

    def test_preexisting_tmp_file_survives_successful_restore(self):
        """A leftover *.okww-tmp already in the directory must survive a
        successful restore: the run's temp file is uniquely named and the
        leftover is never truncated, moved, or deleted."""
        archive = self.working.parent / 'ok-leftover.zip'
        udt.export_config(self.working, archive)
        target = self.working / 'configs' / 'MultiAccountConfig.json'
        target.write_text('{"accounts": ["ORIGINAL"]}', encoding='utf-8')
        leftover = target.with_name(f'{target.name}.okww-tmp')
        leftover.write_text('LEFTOVER-TMP-CONTENT', encoding='utf-8')

        result = udt.import_config(self.working, archive)

        self.assertGreater(result['files'], 0)
        self.assertEqual(
            target.read_text(encoding='utf-8'), '{"accounts": []}')
        self.assertTrue(leftover.exists())
        self.assertEqual(
            leftover.read_text(encoding='utf-8'), 'LEFTOVER-TMP-CONTENT')

    def test_preexisting_tmp_file_survives_mid_write_failure(self):
        """A mid-write failure must remove only this run's unique temp file;
        a pre-existing leftover *.okww-tmp keeps its bytes and stays in place."""
        archive = self.working.parent / 'partial-leftover.zip'
        udt.export_config(self.working, archive)
        target = self.working / 'configs' / 'MultiAccountConfig.json'
        original = b'ORIGINAL-CONTENT'
        target.write_bytes(original)
        leftover = target.with_name(f'{target.name}.okww-tmp')
        leftover.write_text('LEFTOVER-TMP-CONTENT', encoding='utf-8')

        def fail_copy(src, dst, *a, **kw):
            dst.write(b'PARTIAL-DATA')
            raise OSError('mid-write failure')

        with patch.object(udt.shutil, 'copyfileobj', side_effect=fail_copy):
            result = udt.import_config(self.working, archive)

        self.assertEqual(target.read_bytes(), original)
        self.assertTrue(leftover.exists())
        self.assertEqual(
            leftover.read_text(encoding='utf-8'), 'LEFTOVER-TMP-CONTENT')
        leftovers = [p for p in target.parent.glob('*.okww-tmp') if p != leftover]
        self.assertFalse(leftovers)
        self.assertTrue(any('restore' in s for s in result['skipped']))

    def test_later_member_validation_failure_keeps_earlier_config(self):
        """A bad member later in the archive must not have rewritten earlier
        configs: validation runs before any restore write."""
        archive = self.working.parent / 'evil-order.zip'
        with zipfile.ZipFile(archive, 'w') as zf:
            zf.writestr(udt.MANIFEST_NAME, json.dumps({
                'version': 2, 'dirs': ['configs'], 'includes_login': False}))
            zf.writestr('configs/ok.txt', 'archived safe')
            zf.writestr('src/globals.py', 'malicious')
        self.assertEqual(
            (self.working / 'configs' / 'MultiAccountConfig.json').read_text(encoding='utf-8'),
            '{"accounts": []}')
        with self.assertRaises(ValueError):
            udt.import_config(self.working, archive)
        self.assertFalse((self.working / 'configs' / 'ok.txt').exists())
        self.assertEqual(
            (self.working / 'configs' / 'MultiAccountConfig.json').read_text(encoding='utf-8'),
            '{"accounts": []}')

    def test_login_import_requires_caller_confirmation(self):
        """Login state is only restored when the caller independently confirms;
        the archive marker alone cannot enable it."""
        archive = self.working.parent / 'with-login.zip'
        udt.export_config(self.working, archive, include_login=True)
        login_file = self.working / 'cache' / 'playwright' / '.okww_account'
        login_file.write_text('{"session": "OLD"}', encoding='utf-8')

        with self.assertRaises(ValueError):
            udt.import_config(self.working, archive)
        self.assertEqual(login_file.read_text(encoding='utf-8'), '{"session": "OLD"}')

        result = udt.import_config(self.working, archive, include_login=True)
        self.assertIn('cache/playwright', result['dirs'])
        self.assertGreater(result['files'], 0)


if __name__ == '__main__':
    unittest.main()
