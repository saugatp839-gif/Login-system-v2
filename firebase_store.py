# -*- coding: utf-8 -*-
"""Firebase Realtime Database storage adapter for Habib-main.

All application JSON persistence is routed through this module. Legacy JSON
files are read only during the one-time migration and are never the source of
truth after migration.
"""
from __future__ import annotations

import base64
import json
import os
import re
import threading
from pathlib import Path
from typing import Any

_lock = threading.RLock()
_app = None
_db = None


def _decode_secret(value: str) -> str:
    value = (value or '').strip()
    if value.startswith('{'):
        return value
    try:
        decoded = base64.b64decode(value, validate=True).decode('utf-8')
        if decoded.lstrip().startswith('{'):
            return decoded
    except Exception:
        pass
    return value


def initialize():
    """Initialize Firebase Admin once, using Railway environment variables."""
    global _app, _db
    with _lock:
        if _db is not None:
            return _db
        database_url = (os.environ.get('FIREBASE_DATABASE_URL') or '').strip().rstrip('/') + '/'
        raw = os.environ.get('FIREBASE_SERVICE_ACCOUNT_JSON', '').strip()
        file_path = os.environ.get('FIREBASE_SERVICE_ACCOUNT_FILE', '').strip()
        if not database_url or (not raw and not file_path):
            raise RuntimeError(
                'Firebase configuration missing. Set FIREBASE_DATABASE_URL and '
                'FIREBASE_SERVICE_ACCOUNT_JSON (or FIREBASE_SERVICE_ACCOUNT_FILE) in Railway Variables.'
            )
        try:
            import firebase_admin
            from firebase_admin import credentials, db
            if raw:
                info = json.loads(_decode_secret(raw))
                cred = credentials.Certificate(info)
            else:
                cred = credentials.Certificate(file_path)
            try:
                _app = firebase_admin.get_app()
            except ValueError:
                _app = firebase_admin.initialize_app(cred, {'databaseURL': database_url})
            _db = db
            return _db
        except Exception as exc:
            raise RuntimeError(f'Firebase initialization failed: {exc}') from exc


def _ref(path: str = ''):
    db = initialize()
    clean = '/'.join(part for part in str(path).strip('/').split('/') if part)
    return db.reference('/' + clean if clean else '/')


def _firebase_encode(value: Any) -> Any:
    if isinstance(value, (bytes, bytearray)):
        return {'__bytes_hex__': bytes(value).hex()}
    if isinstance(value, dict):
        return {str(k): _firebase_encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_firebase_encode(v) for v in value]
    if isinstance(value, float) and (value != value or value in (float('inf'), float('-inf'))):
        return None
    return value


def _firebase_decode(value: Any) -> Any:
    if isinstance(value, dict):
        if set(value) == {'__bytes_hex__'}:
            try:
                return bytes.fromhex(value['__bytes_hex__'])
            except Exception:
                return b''
        return {k: _firebase_decode(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_firebase_decode(v) for v in value]
    return value


def path_for_file(filename: str) -> str | None:
    """Map both legacy root/data JSON paths to one canonical RTDB location."""
    p = Path(str(filename).replace('\\', '/'))
    name = p.name
    if name.endswith('.tmp'):
        name = name[:-4]
    if name.startswith('group_') and name.endswith('.json'):
        group_id = name[len('group_'):-len('.json')]
        return f'teams/{group_id}'
    mapping = {
        'users.json': 'users',
        'accounts.json': 'accounts',
        'devices.json': 'devices',
        'token_cache.json': 'token_cache',
        'glory.json': 'glory',
        'clan_state.json': 'clan_state',
        'clan_history.json': 'clan_history',
        'coupons.json': 'coupons',
        'notices.json': 'notices',
        'cosmetic_assignments.json': 'cosmetic_assignments',
    }
    return mapping.get(name)


def _to_database_shape(path: str, value: Any) -> Any:
    """Use UID-keyed Firebase objects while preserving legacy list APIs."""
    clean = str(path).strip('/')
    if clean == 'accounts' and isinstance(value, list):
        records = {}
        for index, item in enumerate(value):
            if not isinstance(item, dict):
                records[f'__legacy_record_{index}'] = {'legacy_value': item}
                continue
            uid = str(item.get('uid') or f'__legacy_record_{index}')
            if uid in records and isinstance(records[uid], dict):
                merged = dict(records[uid])
                merged.update(item)
                records[uid] = merged
            else:
                records[uid] = item
        return records
    if clean == 'clan_state' and isinstance(value, list):
        return {str(item): True for item in value if str(item)}
    return value


def _from_database_shape(path: str, value: Any) -> Any:
    clean = str(path).strip('/')
    if clean == 'accounts' and isinstance(value, dict):
        return list(value.values())
    if clean == 'clan_state' and isinstance(value, dict):
        return [key for key, enabled in value.items() if enabled]
    return value


def get_node(path: str, default: Any = None) -> Any:
    value = _ref(path).get()
    if value is None:
        return default
    return _firebase_decode(value)


def set_node(path: str, value: Any) -> None:
    _ref(path).set(_firebase_encode(_to_database_shape(path, value)))


def update_node(path: str, value: dict) -> None:
    _ref(path).update(_firebase_encode(value))


def delete_node(path: str) -> None:
    _ref(path).delete()


def transaction_node(path: str, callback):
    return _firebase_decode(_ref(path).transaction(lambda current: _firebase_encode(callback(_firebase_decode(current)))))


def read_json(filename: str, default: Any = None) -> Any:
    """Read canonical Firebase data; import a legacy file only if node is absent."""
    node = path_for_file(filename)
    if not node:
        with open(filename, 'r', encoding='utf-8') as handle:
            return json.load(handle)
    current = get_node(node, None)
    return _from_database_shape(node, current) if current is not None else default


def write_json(filename: str, value: Any) -> None:
    node = path_for_file(filename)
    if not node:
        parent = os.path.dirname(filename)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(filename, 'w', encoding='utf-8') as handle:
            json.dump(value, handle, ensure_ascii=False)
        return
    set_node(node, value)


def delete_file(filename: str) -> None:
    node = path_for_file(filename)
    if node:
        delete_node(node)
    else:
        try:
            os.remove(filename)
        except FileNotFoundError:
            pass



def upsert_account(record: dict) -> dict:
    """Atomically insert or enrich an account record under /accounts/{uid}."""
    uid = str(record.get('uid') or '')
    if not uid:
        raise ValueError('Account record requires a UID')
    def apply(current):
        accounts = current if isinstance(current, dict) else {}
        merged = dict(accounts.get(uid) or {})
        merged.update(record)
        accounts[uid] = merged
        return accounts
    return transaction_node('accounts', apply) or {}


def update_device(uid: str, record: dict) -> dict:
    def apply(current):
        devices = current if isinstance(current, dict) else {}
        devices[str(uid)] = record
        return devices
    return transaction_node('devices', apply) or {}

def list_team_files(teams_dir: str = '') -> list[str]:
    teams = get_node('teams', {}) or {}
    return [f'group_{key}.json' for key in teams.keys() if str(key)]


def read_team(group_id: str, default: Any = None) -> Any:
    return get_node(f'teams/{group_id}', default)


def write_team(group_id: str, data: Any) -> None:
    set_node(f'teams/{group_id}', data)


def delete_team(group_id: str) -> None:
    delete_node(f'teams/{group_id}')


def _merge_legacy(old: Any, new: Any) -> Any:
    if old is None:
        return new
    if isinstance(old, dict) and isinstance(new, dict):
        merged = dict(old)
        for key, value in new.items():
            merged[key] = _merge_legacy(merged.get(key), value) if key in merged else value
        return merged
    if isinstance(old, list) and isinstance(new, list):
        if all(isinstance(x, dict) for x in old + new):
            result = [dict(x) for x in old]
            positions = {str(x.get('uid') or x.get('id') or json.dumps(x, sort_keys=True)): i for i, x in enumerate(result)}
            for item in new:
                key = str(item.get('uid') or item.get('id') or json.dumps(item, sort_keys=True))
                if key in positions:
                    i = positions[key]
                    result[i] = _merge_legacy(result[i], item)
                else:
                    positions[key] = len(result)
                    result.append(item)
            return result
        result = list(old)
        for item in new:
            if item not in result:
                result.append(item)
        return result
    return old


def migrate_legacy_files(project_dir: str, data_dir: str) -> dict:
    """One-time, non-destructive import of root/data JSON files into RTDB."""
    marker = 'system/migrations/habib_json_to_rtdb_v1'
    marker_data = get_node(marker, None)
    if isinstance(marker_data, dict) and marker_data.get('completed'):
        return {'already_migrated': True, 'migrated': 0, 'skipped': 0}
    candidates = []
    roots = [Path(project_dir), Path(data_dir)]
    for root in roots:
        if root.exists():
            candidates.extend(root.glob('*.json'))
            team_dir = root / 'teams'
            if team_dir.exists():
                candidates.extend(team_dir.glob('group_*.json'))
    migrated = skipped = 0
    for file_path in candidates:
        node = path_for_file(str(file_path))
        if not node:
            continue
        try:
            with file_path.open('r', encoding='utf-8') as handle:
                legacy = json.load(handle)
            legacy = _to_database_shape(node, legacy)
            existing = get_node(node, None)
            if existing is None:
                set_node(node, legacy)
            else:
                merged = _merge_legacy(existing, legacy)
                if merged != existing:
                    set_node(node, merged)
            migrated += 1
        except Exception:
            skipped += 1
    set_node(marker, {'completed': skipped == 0, 'migrated': migrated, 'skipped': skipped})
    return {'already_migrated': False, 'migrated': migrated, 'skipped': skipped}
