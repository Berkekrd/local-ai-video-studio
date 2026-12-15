"""Thread-safe SQLite (WAL) persistence and real-time Server-Sent Events (SSE) broker."""
import json
from pathlib import Path
import queue
import sqlite3
import threading
import time

_DB_LOCK = threading.RLock()
_INITIALIZED_PATHS = set()


def _connect(out_dir: Path) -> sqlite3.Connection:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = out_dir / 'studio.db'
    conn = sqlite3.connect(str(db_path), timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    key = str(db_path.resolve())
    if key not in _INITIALIZED_PATHS:
        with _DB_LOCK:
            if key not in _INITIALIZED_PATHS:
                conn.execute('PRAGMA journal_mode=WAL;')
                conn.execute('PRAGMA synchronous=NORMAL;')
                conn.execute(
                    '''CREATE TABLE IF NOT EXISTS jobs (
                        id TEXT PRIMARY KEY,
                        status TEXT NOT NULL,
                        message TEXT NOT NULL DEFAULT '',
                        spec_json TEXT NOT NULL,
                        plan_json TEXT,
                        events_json TEXT NOT NULL DEFAULT '[]',
                        review_confirmed INTEGER NOT NULL DEFAULT 0,
                        created_at REAL NOT NULL,
                        updated_at REAL NOT NULL
                    )'''
                )
                conn.execute(
                    '''CREATE TABLE IF NOT EXISTS series (
                        id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        description TEXT NOT NULL DEFAULT '',
                        style TEXT NOT NULL,
                        updated_at REAL NOT NULL
                    )'''
                )
                conn.execute('CREATE INDEX IF NOT EXISTS idx_jobs_updated ON jobs(updated_at DESC)')
                conn.commit()
                _INITIALIZED_PATHS.add(key)
    return conn


def upsert_job(out_dir: Path, job: dict):
    now = time.time()
    with _DB_LOCK:
        conn = _connect(out_dir)
        try:
            conn.execute(
                '''INSERT INTO jobs (id, status, message, spec_json, plan_json, events_json, review_confirmed, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                     status=excluded.status,
                     message=excluded.message,
                     spec_json=excluded.spec_json,
                     plan_json=excluded.plan_json,
                     events_json=excluded.events_json,
                     review_confirmed=excluded.review_confirmed,
                     updated_at=excluded.updated_at''',
                (
                    job['id'],
                    job.get('status', 'queued'),
                    job.get('message', ''),
                    json.dumps(job.get('spec') or {}, ensure_ascii=False),
                    json.dumps(job['plan'], ensure_ascii=False) if job.get('plan') is not None else None,
                    json.dumps(job.get('events') or [], ensure_ascii=False),
                    1 if job.get('review_confirmed') else 0,
                    float(job.get('created_at') or now),
                    float(job.get('updated_at') or now),
                ),
            )
            conn.commit()
        finally:
            conn.close()


def delete_job(out_dir: Path, job_id: str):
    with _DB_LOCK:
        conn = _connect(out_dir)
        try:
            conn.execute('DELETE FROM jobs WHERE id = ?', (job_id,))
            conn.commit()
        finally:
            conn.close()


def list_jobs(out_dir: Path, limit: int = 100) -> list[dict]:
    with _DB_LOCK:
        conn = _connect(out_dir)
        try:
            rows = conn.execute(
                'SELECT * FROM jobs ORDER BY updated_at DESC, created_at DESC LIMIT ?',
                (int(limit),),
            ).fetchall()
            out = []
            for row in rows:
                item = {
                    'id': row['id'],
                    'status': row['status'],
                    'message': row['message'],
                    'spec': json.loads(row['spec_json']),
                    'events': json.loads(row['events_json']),
                    'created_at': row['created_at'],
                    'updated_at': row['updated_at'],
                }
                if row['plan_json'] is not None:
                    item['plan'] = json.loads(row['plan_json'])
                if row['review_confirmed']:
                    item['review_confirmed'] = True
                out.append(item)
            return out
        finally:
            conn.close()


def sync_series(out_dir: Path, items: list[dict]):
    now = time.time()
    with _DB_LOCK:
        conn = _connect(out_dir)
        try:
            conn.execute('DELETE FROM series')
            conn.executemany(
                'INSERT INTO series (id, name, description, style, updated_at) VALUES (?, ?, ?, ?, ?)',
                [(s['id'], s['name'], s.get('description', ''), s['style'], now) for s in items],
            )
            conn.commit()
        finally:
            conn.close()


def is_ready(out_dir: Path) -> bool:
    try:
        conn = _connect(out_dir)
        conn.execute('SELECT 1').fetchone()
        conn.close()
        return True
    except Exception:
        return False


class JobEventBus:
    """In-process pub/sub broker feeding real-time Server-Sent Events (SSE) clients."""

    def __init__(self):
        self._lock = threading.Lock()
        self._subs: dict[str, set[queue.Queue]] = {}

    def subscribe(self, job_id: str) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=64)
        with self._lock:
            self._subs.setdefault(job_id, set()).add(q)
        return q

    def unsubscribe(self, job_id: str, q: queue.Queue):
        with self._lock:
            bucket = self._subs.get(job_id)
            if bucket:
                bucket.discard(q)
                if not bucket:
                    self._subs.pop(job_id, None)

    def publish(self, job_id: str, payload: dict):
        with self._lock:
            targets = list(self._subs.get(job_id, ()))
        for q in targets:
            try:
                q.put_nowait(payload)
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait(payload)
                except Exception:
                    pass


event_bus = JobEventBus()
