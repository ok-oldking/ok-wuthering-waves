import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.task import redeem_codes


class TestRedeemCodes(unittest.TestCase):

    def test_codes_active_until_expiry(self):
        expire = redeem_codes.EXPIRE_AT
        self.assertTrue(redeem_codes.codes_active(expire - timedelta(seconds=1)))
        self.assertFalse(redeem_codes.codes_active(expire))
        # 2026-12-14 00:00 UTC+8 is 2026-12-13 16:00 UTC.
        self.assertEqual(expire.astimezone(timezone.utc), datetime(2026, 12, 13, 16, tzinfo=timezone.utc))

    def test_record_per_account(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'record.json'
            self.assertFalse(redeem_codes.is_recorded('100000001', path))
            redeem_codes.save_record('100000001', path)
            self.assertTrue(redeem_codes.is_recorded('100000001', path))
            self.assertFalse(redeem_codes.is_recorded('100000002', path))

    def test_new_code_is_not_recorded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'record.json'
            path.write_text('{"100000001": ["OLDCODE"]}', encoding='utf-8')
            self.assertFalse(redeem_codes.is_recorded('100000001', path))
            redeem_codes.save_record('100000001', path)
            self.assertTrue(redeem_codes.is_recorded('100000001', path))
            self.assertIn('OLDCODE', redeem_codes.load_records(path)['100000001'])

    def test_cooldown_helper(self):
        self.assertGreater(redeem_codes.REDEEM_COOLDOWN_SECONDS, 0)
        self.assertFalse(redeem_codes.wait_before_code(0))  # first code: no wait
        self.assertTrue(redeem_codes.wait_before_code(1))
        self.assertTrue(redeem_codes.wait_before_code(2))


if __name__ == '__main__':
    unittest.main()
