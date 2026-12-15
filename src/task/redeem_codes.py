"""Hard-coded redemption codes and the per-account record, kept free of task imports for config.py."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Version 4.0 livestream codes (2026-12-11). They expire 2026-12-14 00:00 UTC+8 on every server.
CODES = ['NEWFEDERATION', 'CHAPTEROFTHEYEAR', 'MECHREADY']
EXPIRE_AT = datetime(2026, 12, 14, tzinfo=timezone(timedelta(hours=8)))
RECORD_FILE = Path('configs') / 'redeem_code_record.json'

# The game server rate-limits consecutive redemptions: firing the codes back-to-back
# succeeds only for the first one and the rest are silently rejected. Wait between codes.
REDEEM_COOLDOWN_SECONDS = 3.0


def wait_before_code(index):
    """True when a cooldown is needed before redeeming ``index`` (0-based)."""
    return index > 0


def codes_active(now=None):
    return (now or datetime.now(timezone.utc)) < EXPIRE_AT


def load_records(path=None):
    try:
        return json.loads(Path(path or RECORD_FILE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def is_recorded(uid, path=None):
    """True when every current code was already run for this account (UID)."""
    return set(CODES) <= set(load_records(path).get(uid, []))


def save_record(uid, path=None):
    path = Path(path or RECORD_FILE)
    records = load_records(path)
    records[uid] = sorted(set(records.get(uid, [])) | set(CODES))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, indent=2), encoding='utf-8')
