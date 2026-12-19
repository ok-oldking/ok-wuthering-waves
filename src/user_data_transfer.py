"""Export and import OK-WW user data (configs and the cloud browser profile).

A downloaded green package never contains personal data on purpose. Moving to a
new package therefore means copying user data over by hand. This module makes
that a single zip export/import, with a safety backup before overwriting.

Scope (official OK-WW only)::

    configs/**               task settings, MultiAccountConfig.json, key calibration
    cache/playwright/**      CDP browser profile (where login cookies actually live)

Never touches source code, logs, screenshots, Playwright runtime caches, or any
other directory. Reads/writes files only: no network, no parsing of account data.
"""
from __future__ import annotations

import datetime
import json
import shutil
import zipfile
from pathlib import Path

COPY_DIRS = ('configs', 'cache/playwright')
MANIFEST_NAME = 'userdata-manifest.json'


def export_config(working: Path, archive_path: Path, *, progress=None) -> dict:
    """Export user data under ``working`` into a zip. Returns stats."""
    working = Path(working)
    archive_path = Path(archive_path)
    if not working.is_dir():
        raise ValueError(f'working directory does not exist: {working}')
    archive_path.parent.mkdir(parents=True, exist_ok=True)

    dirs = [rel for rel in COPY_DIRS if (working / rel).is_dir()]
    files = 0
    total = 0
    tmp = archive_path.with_suffix('.zip.tmp')
    with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel in dirs:
            for path in sorted((working / rel).rglob('*')):
                if not path.is_file():
                    continue
                zf.write(path, path.relative_to(working).as_posix())
                files += 1
                total += path.stat().st_size
        zf.writestr(MANIFEST_NAME, json.dumps({
            'version': 1,
            'created_at': datetime.datetime.now().isoformat(timespec='seconds'),
            'dirs': dirs, 'files': files, 'bytes': total,
        }, ensure_ascii=False, indent=2))
    tmp.replace(archive_path)
    if progress:
        progress(f'exported {files} files')
    return {'files': files, 'bytes': total, 'dirs': dirs, 'archive': str(archive_path)}


def inspect_archive(archive_path: Path) -> dict:
    """Read the manifest for a pre-import preview. No extraction, no changes."""
    archive_path = Path(archive_path)
    if not archive_path.is_file():
        raise ValueError(f'export file does not exist: {archive_path}')
    with zipfile.ZipFile(archive_path, 'r') as zf:
        try:
            data = json.loads(zf.read(MANIFEST_NAME).decode('utf-8'))
        except (KeyError, ValueError):
            raise ValueError('not a valid OK-WW config export (missing manifest)')
    if not isinstance(data, dict) or not data.get('dirs'):
        raise ValueError('export manifest is damaged')
    return data


def import_config(working: Path, archive_path: Path, *, progress=None) -> dict:
    """Restore user data from a zip, backing up current data first."""
    working = Path(working)
    archive_path = Path(archive_path)
    if not working.is_dir():
        raise ValueError(f'working directory does not exist: {working}')
    info = inspect_archive(archive_path)

    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    backup_root = working.parent / f'_userdata_backup_{stamp}'
    for rel in info['dirs']:
        target = working / rel
        if not target.exists():
            continue
        keeper = backup_root / rel
        keeper.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(target, keeper, dirs_exist_ok=True) if target.is_dir() else shutil.copy2(target, keeper)
        if progress:
            progress(f'backed up {rel}')

    files = 0
    with zipfile.ZipFile(archive_path, 'r') as zf:
        for member in zf.infolist():
            if member.is_dir() or member.filename == MANIFEST_NAME:
                continue
            rel = Path(member.filename)
            if rel.is_absolute() or '..' in rel.parts:
                continue
            target = working / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member) as src, open(target, 'wb') as dst:
                shutil.copyfileobj(src, dst)
            files += 1
    if progress:
        progress(f'imported {files} files')
    return {'files': files, 'backup': str(backup_root), 'dirs': info['dirs']}


def default_export_path(working: Path) -> Path:
    """Default export filename on the desktop, with a timestamp."""
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    desktop = Path.home() / 'Desktop'
    if not desktop.is_dir():
        desktop = Path.home()
    return desktop / f'okww-config-{stamp}.zip'
