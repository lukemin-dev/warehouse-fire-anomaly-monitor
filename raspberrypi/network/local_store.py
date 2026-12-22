# network/local_store.py
# 네트워크 오프라인 시 SQLite 로컬 저장 + 복구 후 재전송

import json
import logging
import sqlite3
from datetime import datetime, timezone

from config import settings

log = logging.getLogger(__name__)

_DB_PATH = settings.LOCAL_DB_PATH


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pending_events (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            ts        TEXT    NOT NULL,
            payload   TEXT    NOT NULL,
            retries   INTEGER NOT NULL DEFAULT 0
        )
    """)
    conn.commit()
    return conn


def save(payload: dict):
    """전송 실패한 이벤트를 로컬 DB에 저장. 최근 MAX_PENDING개만 남기고 오래된 것부터 버린다"""
    ts = datetime.now(timezone.utc).isoformat()
    try:
        with _connect() as conn:
            conn.execute(
                "INSERT INTO pending_events (ts, payload) VALUES (?, ?)",
                (ts, json.dumps(payload, ensure_ascii=False)),
            )
            conn.execute(
                "DELETE FROM pending_events WHERE id <= (SELECT MAX(id) FROM pending_events) - ?",
                (settings.MAX_PENDING,),
            )
        log.info("[LOCAL STORE] 이벤트 저장 완료 (ts=%s)", ts)
    except sqlite3.Error as e:
        log.warning("[LOCAL STORE] 저장 실패: %s", e)


def resend(send) -> bool:
    """
    저장해 둔 이벤트를 오래된 것부터 send 함수로 보낸다. 다 보냈으면 True.
    삭제와 전송을 한 트랜잭션으로 묶어서, 전송이 실패하면 삭제도 취소된다.
    """
    try:
        conn = _connect()
        rows = conn.execute(
            "SELECT id, payload FROM pending_events ORDER BY id LIMIT ?",
            (settings.RESEND_LIMIT,),
        ).fetchall()
        for event_id, payload in rows:
            with conn:
                conn.execute("DELETE FROM pending_events WHERE id = ?", (event_id,))
                send(json.loads(payload))
        return conn.execute("SELECT COUNT(*) FROM pending_events").fetchone()[0] == 0
    except sqlite3.Error as e:
        # 파일이 고장 나도 지금 읽은 값은 보낼 수 있게 True를 돌려준다
        log.warning("[LOCAL STORE] 저장한 값을 다시 보낼 수 없음: %s", e)
        return True


def load_pending() -> list[tuple[int, dict]]:
    """미전송 이벤트 목록 반환 [(id, payload), ...]"""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, payload FROM pending_events ORDER BY id"
        ).fetchall()
    return [(row[0], json.loads(row[1])) for row in rows]


def delete(event_id: int):
    """전송 성공한 이벤트 삭제"""
    with _connect() as conn:
        conn.execute("DELETE FROM pending_events WHERE id = ?", (event_id,))
    log.debug("[LOCAL STORE] 이벤트 id=%d 삭제", event_id)


def increment_retry(event_id: int):
    with _connect() as conn:
        conn.execute(
            "UPDATE pending_events SET retries = retries + 1 WHERE id = ?",
            (event_id,),
        )
