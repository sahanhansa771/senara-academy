import json
import secrets
import os
import sqlite3
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip()


def _pg_conn():
    import psycopg
    from psycopg.rows import dict_row
    url = DATABASE_URL.replace("&channel_binding=require", "").replace("?channel_binding=require&", "?")
    return psycopg.connect(url, row_factory=dict_row, autocommit=True)


def _sqlite_conn():
    conn = sqlite3.connect("senara_academy_local.db", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def is_postgres() -> bool:
    return DATABASE_URL.startswith("postgres://") or DATABASE_URL.startswith("postgresql://")


def init_db() -> None:
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id SERIAL PRIMARY KEY,
                        student_key TEXT UNIQUE NOT NULL,
                        display_name TEXT NOT NULL DEFAULT 'Student',
                        exam_level TEXT NOT NULL DEFAULT 'AL',
                        is_pro BOOLEAN NOT NULL DEFAULT FALSE,
                        pro_until TEXT DEFAULT '',
                        total_correct INTEGER NOT NULL DEFAULT 0,
                        total_attempted INTEGER NOT NULL DEFAULT 0,
                        streak INTEGER NOT NULL DEFAULT 0,
                        created_at TIMESTAMPTZ DEFAULT NOW()
                    );
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS quiz_attempts (
                        id SERIAL PRIMARY KEY,
                        student_key TEXT NOT NULL,
                        exam_level TEXT NOT NULL,
                        subject TEXT NOT NULL,
                        topic TEXT NOT NULL,
                        score INTEGER NOT NULL,
                        total INTEGER NOT NULL,
                        created_at TIMESTAMPTZ DEFAULT NOW()
                    );
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS pro_requests (
                        id SERIAL PRIMARY KEY,
                        student_key TEXT NOT NULL,
                        display_name TEXT NOT NULL,
                        phone TEXT DEFAULT '',
                        note TEXT DEFAULT '',
                        slip_b64 TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'pending',
                        created_at TIMESTAMPTZ DEFAULT NOW()
                    );
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS lessons (
                        id SERIAL PRIMARY KEY,
                        teacher_name TEXT NOT NULL,
                        exam_level TEXT NOT NULL DEFAULT 'AL',
                        subject TEXT NOT NULL,
                        topic TEXT NOT NULL DEFAULT '',
                        title TEXT NOT NULL,
                        description TEXT DEFAULT '',
                        source_type TEXT NOT NULL DEFAULT 'telegram',
                        tg_file_id TEXT DEFAULT '',
                        tg_message_id TEXT DEFAULT '',
                        video_url TEXT DEFAULT '',
                        ai_summary TEXT DEFAULT '',
                        views INTEGER NOT NULL DEFAULT 0,
                        created_at TIMESTAMPTZ DEFAULT NOW()
                    );
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS bot_feed (
                        id SERIAL PRIMARY KEY,
                        student_name TEXT NOT NULL DEFAULT 'Student',
                        exam_level TEXT NOT NULL DEFAULT 'AL',
                        subject TEXT NOT NULL DEFAULT 'General',
                        topic TEXT DEFAULT '',
                        q_type TEXT NOT NULL DEFAULT 'qa',
                        question TEXT NOT NULL,
                        answer TEXT NOT NULL,
                        created_at TIMESTAMPTZ DEFAULT NOW()
                    );
                """)
                cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS sync_code TEXT DEFAULT '';")
                cur.execute("""CREATE TABLE IF NOT EXISTS teachers (
                    id SERIAL PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL, workspace_name TEXT DEFAULT 'My Workspace',
                    subjects TEXT DEFAULT '[]', created_at TIMESTAMPTZ DEFAULT NOW()
                );""")
                cur.execute("ALTER TABLE lessons ADD COLUMN IF NOT EXISTS teacher_id INTEGER REFERENCES teachers(id) ON DELETE CASCADE;")
                cur.execute("ALTER TABLE lessons ADD COLUMN IF NOT EXISTS is_free BOOLEAN NOT NULL DEFAULT TRUE;")
                cur.execute("ALTER TABLE lessons ADD COLUMN IF NOT EXISTS price_label TEXT DEFAULT '';" )
                cur.execute("ALTER TABLE bot_feed ADD COLUMN IF NOT EXISTS tg_user_id TEXT DEFAULT '';")
                cur.execute("ALTER TABLE bot_feed ADD COLUMN IF NOT EXISTS sync_code TEXT DEFAULT '';")
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS generated_bank (
                        id SERIAL PRIMARY KEY,
                        exam_level TEXT NOT NULL DEFAULT 'AL',
                        subject TEXT NOT NULL,
                        topic TEXT NOT NULL,
                        branch TEXT NOT NULL DEFAULT '',
                        question_json TEXT NOT NULL,
                        created_at TIMESTAMPTZ DEFAULT NOW()
                    );
                """)
    else:
        conn = _sqlite_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_key TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL DEFAULT 'Student',
                exam_level TEXT NOT NULL DEFAULT 'AL',
                is_pro INTEGER NOT NULL DEFAULT 0,
                pro_until TEXT DEFAULT '',
                total_correct INTEGER NOT NULL DEFAULT 0,
                total_attempted INTEGER NOT NULL DEFAULT 0,
                streak INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS quiz_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_key TEXT NOT NULL,
                exam_level TEXT NOT NULL,
                subject TEXT NOT NULL,
                topic TEXT NOT NULL,
                score INTEGER NOT NULL,
                total INTEGER NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS pro_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_key TEXT NOT NULL,
                display_name TEXT NOT NULL,
                phone TEXT DEFAULT '',
                note TEXT DEFAULT '',
                slip_b64 TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS lessons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                teacher_name TEXT NOT NULL,
                exam_level TEXT NOT NULL DEFAULT 'AL',
                subject TEXT NOT NULL,
                topic TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                source_type TEXT NOT NULL DEFAULT 'telegram',
                tg_file_id TEXT DEFAULT '',
                tg_message_id TEXT DEFAULT '',
                video_url TEXT DEFAULT '',
                ai_summary TEXT DEFAULT '',
                views INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS bot_feed (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_name TEXT NOT NULL DEFAULT 'Student',
                exam_level TEXT NOT NULL DEFAULT 'AL',
                subject TEXT NOT NULL DEFAULT 'General',
                topic TEXT DEFAULT '',
                q_type TEXT NOT NULL DEFAULT 'qa',
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
        """)
        for tbl, col in [("users", "sync_code"), ("bot_feed", "tg_user_id"), ("bot_feed", "sync_code")]:
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
            if col not in cols:
                conn.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} TEXT DEFAULT ''")
        conn.execute("""CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL, workspace_name TEXT DEFAULT 'My Workspace',
            subjects TEXT DEFAULT '[]', created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )""")
        lesson_cols = [r[1] for r in conn.execute("PRAGMA table_info(lessons)").fetchall()]
        if "teacher_id" not in lesson_cols: conn.execute("ALTER TABLE lessons ADD COLUMN teacher_id INTEGER REFERENCES teachers(id)")
        if "is_free" not in lesson_cols: conn.execute("ALTER TABLE lessons ADD COLUMN is_free INTEGER NOT NULL DEFAULT 1")
        if "price_label" not in lesson_cols: conn.execute("ALTER TABLE lessons ADD COLUMN price_label TEXT DEFAULT ''")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS generated_bank (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                exam_level TEXT NOT NULL DEFAULT 'AL',
                subject TEXT NOT NULL,
                topic TEXT NOT NULL,
                branch TEXT NOT NULL DEFAULT '',
                question_json TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()
        conn.close()
    _migrate_v4()


def create_pro_request(student_key: str, display_name: str, phone: str, note: str, slip_b64: str) -> int:
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO pro_requests (student_key, display_name, phone, note, slip_b64)
                    VALUES (%s, %s, %s, %s, %s) RETURNING id;
                """, (student_key[:64], display_name[:50], phone[:30], note[:200], slip_b64))
                return int(cur.fetchone()["id"])
    else:
        conn = _sqlite_conn()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO pro_requests (student_key, display_name, phone, note, slip_b64)
            VALUES (?, ?, ?, ?, ?);
        """, (student_key[:64], display_name[:50], phone[:30], note[:200], slip_b64))
        conn.commit()
        rid = int(cur.lastrowid)
        conn.close()
        return rid


def create_lesson(
    teacher_name: str,
    exam_level: str,
    subject: str,
    topic: str,
    title: str,
    description: str,
    source_type: str,
    tg_file_id: str = "",
    tg_message_id: str = "",
    video_url: str = "",
    ai_summary: str = "",
    teacher_id: int = 0,
    is_free: bool = True,
    price_label: str = "",
) -> int:
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO lessons (teacher_name, exam_level, subject, topic, title, description, source_type, tg_file_id, tg_message_id, video_url, ai_summary, teacher_id, is_free, price_label)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
                """, (teacher_name[:60], exam_level[:10], subject[:60], topic[:120], title[:140], description[:600], source_type[:20], tg_file_id[:200], tg_message_id[:60], video_url[:400], ai_summary[:1500], teacher_id or None, is_free, price_label[:60]))
                return int(cur.fetchone()["id"])
    else:
        conn = _sqlite_conn()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO lessons (teacher_name, exam_level, subject, topic, title, description, source_type, tg_file_id, tg_message_id, video_url, ai_summary, teacher_id, is_free, price_label)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (teacher_name[:60], exam_level[:10], subject[:60], topic[:120], title[:140], description[:600], source_type[:20], tg_file_id[:200], tg_message_id[:60], video_url[:400], ai_summary[:1500], teacher_id or None, int(is_free), price_label[:60]))
        conn.commit()
        lid = int(cur.lastrowid)
        conn.close()
        return lid


def get_lesson(lesson_id: int) -> Optional[Dict[str, Any]]:
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM lessons WHERE id = %s;", (lesson_id,))
                row = cur.fetchone()
                return dict(row) if row else None
    else:
        conn = _sqlite_conn()
        row = conn.execute("SELECT * FROM lessons WHERE id = ?;", (lesson_id,)).fetchone()
        conn.close()
        return dict(row) if row else None


def increment_lesson_view(lesson_id: int) -> None:
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE lessons SET views = views + 1 WHERE id = %s;", (lesson_id,))
    else:
        conn = _sqlite_conn()
        conn.execute("UPDATE lessons SET views = views + 1 WHERE id = ?;", (lesson_id,))
        conn.commit()
        conn.close()


def delete_lesson(lesson_id: int) -> bool:
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM lessons WHERE id = %s RETURNING id;", (lesson_id,))
                return cur.fetchone() is not None
    else:
        conn = _sqlite_conn()
        cur = conn.cursor()
        cur.execute("DELETE FROM lessons WHERE id = ?;", (lesson_id,))
        ok = cur.rowcount > 0
        conn.commit()
        conn.close()
        return ok


def log_bot_item(
    student_name: str,
    exam_level: str,
    subject: str,
    topic: str,
    q_type: str,
    question: str,
    answer: str,
    tg_user_id: str = "",
    sync_code: str = "",
) -> int:
    s_name = (student_name or "Student").strip().split()[0][:30]
    s_code = (sync_code or "").strip().upper()[:20]
    t_uid = (tg_user_id or "").strip()[:32]
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO bot_feed (student_name, exam_level, subject, topic, q_type, question, answer, tg_user_id, sync_code)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
                """, (s_name, exam_level[:10], subject[:50], topic[:120], q_type[:20], question[:1500], answer[:4000], t_uid, s_code))
                return int(cur.fetchone()["id"])
    else:
        conn = _sqlite_conn()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO bot_feed (student_name, exam_level, subject, topic, q_type, question, answer, tg_user_id, sync_code)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (s_name, exam_level[:10], subject[:50], topic[:120], q_type[:20], question[:1500], answer[:4000], t_uid, s_code))
        conn.commit()
        rid = int(cur.lastrowid)
        conn.close()
        return rid


def list_bot_feed(subject: str = "", sync_code: str = "", scope: str = "all", limit: int = 40) -> List[Dict[str, Any]]:
    clauses, params = [], []
    ph = "%s" if is_postgres() else "?"
    if subject.strip():
        clauses.append(f"subject = {ph}")
        params.append(subject.strip())
    if scope == "mine":
        sc = (sync_code or "").strip().upper()
        if not sc:
            return []
        clauses.append(f"sync_code = {ph}")
        params.append(sc)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(f"""
                    SELECT id, student_name, exam_level, subject, topic, q_type, question, answer, created_at
                    FROM bot_feed {where}
                    ORDER BY id DESC LIMIT %s;
                """, tuple(params + [limit]))
                rows = []
                for r in cur.fetchall():
                    d = dict(r)
                    d["created_at"] = str(d["created_at"])[:16]
                    rows.append(d)
                return rows
    else:
        conn = _sqlite_conn()
        rows = [dict(r) for r in conn.execute(f"""
            SELECT id, student_name, exam_level, subject, topic, q_type, question, answer, created_at
            FROM bot_feed {where}
            ORDER BY id DESC LIMIT ?;
        """, tuple(params + [limit])).fetchall()]
        conn.close()
        return rows


def get_student_profile_by_code(sync_code: str, student_key: str = "") -> Dict[str, Any]:
    sc = (sync_code or "").strip().upper()
    sk = (student_key or "").strip()
    if not sc and not sk:
        return {"linked": False, "my_questions_count": 0, "recent_quizzes": []}
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS cnt, MAX(student_name) AS sname FROM bot_feed WHERE sync_code = %s;", (sc or sk,))
                bf = cur.fetchone()
                cur.execute("SELECT student_key, display_name, total_correct, total_attempted, streak, is_pro FROM users WHERE sync_code = %s OR student_key = %s LIMIT 1;", (sc, sk))
                u = cur.fetchone()
                q_key = (u["student_key"] if u else None) or sk
                recent = []
                if q_key:
                    cur.execute("SELECT exam_level, subject, topic, score, total, created_at FROM quiz_attempts WHERE student_key = %s ORDER BY id DESC LIMIT 8;", (q_key,))
                    recent = [{"exam_level": r["exam_level"], "subject": r["subject"], "topic": r["topic"], "score": r["score"], "total": r["total"], "created_at": str(r["created_at"])[:16]} for r in cur.fetchall()]
                return {
                    "linked": bool(sc),
                    "sync_code": sc or sk,
                    "my_questions_count": int(bf["cnt"] or 0),
                    "display_name": (u["display_name"] if u else None) or bf["sname"] or "Student",
                    "total_correct": int(u["total_correct"]) if u else 0,
                    "total_attempted": int(u["total_attempted"]) if u else 0,
                    "streak": int(u["streak"]) if u else 0,
                    "is_pro": bool(u["is_pro"]) if u else False,
                    "recent_quizzes": recent,
                }
    else:
        conn = _sqlite_conn()
        bf = conn.execute("SELECT COUNT(*) AS cnt, MAX(student_name) AS sname FROM bot_feed WHERE sync_code = ?;", (sc or sk,)).fetchone()
        u = conn.execute("SELECT student_key, display_name, total_correct, total_attempted, streak, is_pro FROM users WHERE sync_code = ? OR student_key = ? LIMIT 1;", (sc, sk)).fetchone()
        q_key = (u["student_key"] if u else None) or sk
        recent = []
        if q_key:
            recent = [dict(r) for r in conn.execute("SELECT exam_level, subject, topic, score, total, created_at FROM quiz_attempts WHERE student_key = ? ORDER BY id DESC LIMIT 8;", (q_key,)).fetchall()]
        conn.close()
        return {
            "linked": bool(sc),
            "sync_code": sc or sk,
            "my_questions_count": int(bf["cnt"] or 0),
            "display_name": (u["display_name"] if u else None) or bf["sname"] or "Student",
            "total_correct": int(u["total_correct"]) if u else 0,
            "total_attempted": int(u["total_attempted"]) if u else 0,
            "streak": int(u["streak"]) if u else 0,
            "is_pro": bool(u["is_pro"]) if u else False,
            "recent_quizzes": recent,
        }


def link_student_code(student_key: str, display_name: str, sync_code: str) -> None:
    raw_sc = (sync_code or "").strip().upper()[:20]
    # Only genuine Telegram SN-... codes belong in sync_code; never treat WEB-... as Telegram linked
    sc = raw_sc if raw_sc.startswith("SN-") else ""
    sk = (student_key or "guest").strip()[:64]
    dn = (display_name or "Student").strip()[:40]
    if not sk:
        return
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO users (student_key, display_name, sync_code)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (student_key) DO UPDATE SET
                        sync_code = CASE WHEN EXCLUDED.sync_code <> '' THEN EXCLUDED.sync_code ELSE users.sync_code END,
                        display_name = CASE
                            WHEN EXCLUDED.display_name IS NOT NULL AND EXCLUDED.display_name <> '' AND EXCLUDED.display_name <> 'Student'
                            THEN EXCLUDED.display_name
                            ELSE users.display_name
                        END;
                """, (sk, dn, sc))
    else:
        conn = _sqlite_conn()
        conn.execute("""
            INSERT INTO users (student_key, display_name, sync_code)
            VALUES (?, ?, ?)
            ON CONFLICT(student_key) DO UPDATE SET
                sync_code = CASE WHEN excluded.sync_code <> '' THEN excluded.sync_code ELSE users.sync_code END,
                display_name = CASE
                    WHEN excluded.display_name IS NOT NULL AND excluded.display_name <> '' AND excluded.display_name <> 'Student'
                    THEN excluded.display_name
                    ELSE users.display_name
                END;
        """, (sk, dn, sc))
        conn.commit()
        conn.close()


def get_teacher_by_email(email: str):
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM teachers WHERE email=%s",(email.lower(),)); r=cur.fetchone(); return dict(r) if r else None
    conn=_sqlite_conn(); r=conn.execute("SELECT * FROM teachers WHERE email=?",(email.lower(),)).fetchone(); conn.close(); return dict(r) if r else None


def update_lesson_access(lesson_id: int, teacher_id: int, is_free: bool, price_label: str):
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE lessons SET is_free=%s,price_label=%s WHERE id=%s AND teacher_id=%s RETURNING id",(is_free,price_label[:60],lesson_id,teacher_id)); return cur.fetchone() is not None
    conn=_sqlite_conn(); cur=conn.execute("UPDATE lessons SET is_free=?,price_label=? WHERE id=? AND teacher_id=?",(int(is_free),price_label[:60],lesson_id,teacher_id)); conn.commit(); ok=cur.rowcount>0; conn.close(); return ok


def delete_teacher_lesson(lesson_id: int, teacher_id: int):
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM lessons WHERE id=%s AND teacher_id=%s RETURNING id",(lesson_id,teacher_id)); return cur.fetchone() is not None
    conn=_sqlite_conn(); cur=conn.execute("DELETE FROM lessons WHERE id=? AND teacher_id=?",(lesson_id,teacher_id)); conn.commit(); ok=cur.rowcount>0; conn.close(); return ok


def save_harvested_mcqs(exam_level: str, subject: str, topic: str, branch: str, questions: List[Dict[str, Any]]) -> int:
    saved = 0
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT question_json FROM generated_bank WHERE LOWER(subject) = LOWER(%s) ORDER BY id DESC LIMIT 400;", (subject[:60],))
                existing = {json.loads(r["question_json"]).get("question", "").strip() for r in cur.fetchall() if r.get("question_json")}
                for q in questions:
                    qt = (q.get("question") or q.get("prompt") or "").strip()
                    if not qt or qt in existing:
                        continue
                    existing.add(qt)
                    cur.execute(
                        "INSERT INTO generated_bank (exam_level, subject, topic, branch, question_json) VALUES (%s, %s, %s, %s, %s);",
                        (exam_level[:10], subject[:60], topic[:140], branch[:140], json.dumps(q, ensure_ascii=False)),
                    )
                    saved += 1
    else:
        conn = _sqlite_conn()
        rows = conn.execute("SELECT question_json FROM generated_bank WHERE LOWER(subject) = LOWER(?) ORDER BY id DESC LIMIT 400;", (subject[:60],)).fetchall()
        existing = {json.loads(r["question_json"]).get("question", "").strip() for r in rows if r["question_json"]}
        for q in questions:
            qt = (q.get("question") or q.get("prompt") or "").strip()
            if not qt or qt in existing:
                continue
            existing.add(qt)
            conn.execute(
                "INSERT INTO generated_bank (exam_level, subject, topic, branch, question_json) VALUES (?, ?, ?, ?, ?);",
                (exam_level[:10], subject[:60], topic[:140], branch[:140], json.dumps(q, ensure_ascii=False)),
            )
            saved += 1
        conn.commit()
        conn.close()
    return saved


def list_harvested_mcqs(exam_level: str = "", subject: str = "", limit: int = 300) -> List[Dict[str, Any]]:
    clauses, params = [], []
    ph = "%s" if is_postgres() else "?"
    if exam_level.strip():
        clauses.append(f"UPPER(exam_level) = UPPER({ph})")
        params.append(exam_level.strip())
    if subject.strip():
        clauses.append(f"LOWER(subject) = LOWER({ph})")
        params.append(subject.strip())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT id, exam_level, subject, topic, branch, question_json FROM generated_bank {where} ORDER BY id DESC LIMIT %s;", tuple(params + [limit]))
                return [dict(r) for r in cur.fetchall()]
    else:
        conn = _sqlite_conn()
        rows = [dict(r) for r in conn.execute(f"SELECT id, exam_level, subject, topic, branch, question_json FROM generated_bank {where} ORDER BY id DESC LIMIT ?;", tuple(params + [limit])).fetchall()]
        conn.close()
        return rows


def count_harvested_mcqs_by_subject(exam_level: str = "") -> Dict[str, int]:
    el = (exam_level or "").strip().upper()
    where = "WHERE UPPER(exam_level) = ?" if el else ""
    params = (el,) if el else ()
    rows = _exec(f"SELECT LOWER(subject) AS sub, COUNT(*) AS cnt FROM generated_bank {where} GROUP BY LOWER(subject)", params, fetch="all") or []
    return {str(r.get("sub") or "").strip(): int(r.get("cnt") or 0) for r in rows if r.get("sub")}


def count_harvested_mcqs() -> int:
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS cnt FROM generated_bank;")
                return int(cur.fetchone()["cnt"] or 0)
    else:
        conn = _sqlite_conn()
        cnt = conn.execute("SELECT COUNT(*) FROM generated_bank;").fetchone()[0]
        conn.close()
        return int(cnt or 0)

# ======================================================================
# v4 additions. These use one backend-neutral helper so each query is
# written once. SQL uses ? placeholders; they are converted for Postgres.
# ======================================================================

PRO_DAYS = 30


def _exec(sql, params=(), fetch=None):
    """fetch: None -> rowcount, "one" -> dict|None, "all" -> list[dict]."""
    params = tuple(params)
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql.replace("?", "%s"), params)
                if fetch == "one":
                    row = cur.fetchone()
                    return dict(row) if row else None
                if fetch == "all":
                    return [dict(r) for r in cur.fetchall()]
                return cur.rowcount
    conn = _sqlite_conn()
    try:
        cur = conn.execute(sql, params)
        if fetch == "one":
            row = cur.fetchone()
            out = dict(row) if row else None
        elif fetch == "all":
            out = [dict(r) for r in cur.fetchall()]
        else:
            out = cur.rowcount
        conn.commit()
        return out
    finally:
        conn.close()


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _ts(value) -> str:
    return str(value)[:16] if value is not None else ""


def new_access_code() -> str:
    return secrets.token_hex(3).upper()


def pro_active(is_pro, pro_until) -> bool:
    """Flagged Pro and not past its end date. A flag with no end date is a
    legacy lifetime grant."""
    if not is_pro:
        return False
    if not pro_until:
        return True
    return str(pro_until) >= _today()


def _migrate_v4() -> None:
    pg = is_postgres()
    ts = "TIMESTAMPTZ DEFAULT NOW()" if pg else "DATETIME DEFAULT CURRENT_TIMESTAMP"
    _exec(f"""CREATE TABLE IF NOT EXISTS student_unlocks (
        student_key TEXT NOT NULL,
        teacher_id INTEGER NOT NULL,
        created_at {ts},
        PRIMARY KEY (student_key, teacher_id)
    )""")
    for table, col, decl in [("teachers", "access_code", "TEXT DEFAULT ''"),
                             ("users", "last_day", "TEXT DEFAULT ''")]:
        if pg:
            _exec(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {decl}")
        else:
            cols = [r["name"] for r in _exec(f"PRAGMA table_info({table})", (), "all")]
            if col not in cols:
                _exec(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
    for t in _exec("SELECT id FROM teachers WHERE access_code IS NULL OR access_code = ''", (), "all"):
        _exec("UPDATE teachers SET access_code = ? WHERE id = ?", (new_access_code(), t["id"]))
    _exec(f"""CREATE TABLE IF NOT EXISTS teacher_tutorials (
        id {'SERIAL PRIMARY KEY' if pg else 'INTEGER PRIMARY KEY AUTOINCREMENT'},
        lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
        teacher_id INTEGER NOT NULL REFERENCES teachers(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        filename TEXT NOT NULL,
        object_key TEXT NOT NULL UNIQUE,
        content_type TEXT NOT NULL,
        size_bytes INTEGER NOT NULL DEFAULT 0,
        created_at {ts}
    )""")
    _exec("CREATE INDEX IF NOT EXISTS idx_tutorials_lesson ON teacher_tutorials (lesson_id)")
    _exec("CREATE INDEX IF NOT EXISTS idx_lessons_teacher ON lessons (teacher_id)")
    _exec("CREATE INDEX IF NOT EXISTS idx_pro_requests_student ON pro_requests (student_key)")
    _exec("""CREATE TABLE IF NOT EXISTS topical_walkthroughs (
        id TEXT PRIMARY KEY,
        exam_level TEXT NOT NULL DEFAULT 'AL',
        subject TEXT NOT NULL,
        topic TEXT NOT NULL DEFAULT '',
        type TEXT NOT NULL DEFAULT 'mcq',
        data_json TEXT NOT NULL,
        created_at {ts}
    )""".format(ts="TIMESTAMPTZ DEFAULT NOW()" if is_postgres() else "DATETIME DEFAULT CURRENT_TIMESTAMP"))
    _exec("""CREATE TABLE IF NOT EXISTS walkthrough_done (
        student_key TEXT NOT NULL,
        question_id TEXT NOT NULL,
        done_at {ts},
        PRIMARY KEY (student_key, question_id)
    )""".format(ts="TIMESTAMPTZ DEFAULT NOW()" if is_postgres() else "DATETIME DEFAULT CURRENT_TIMESTAMP"))
    _exec("CREATE INDEX IF NOT EXISTS idx_wt_done_student ON walkthrough_done (student_key)")
    _exec("""CREATE TABLE IF NOT EXISTS ai_daily_usage (
        student_key TEXT NOT NULL,
        day TEXT NOT NULL,
        used_count INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (student_key, day)
    )""")
    # Older builds bumped "streak" on every quiz, so it was really a quiz counter.
    # Real day-streaks always carry a last_day, so reset only the legacy ones.
    _exec("UPDATE users SET streak = 0 WHERE (last_day IS NULL OR last_day = '') AND streak > 0")
    for table, col, decl in [
        ("teachers", "bank_details", "TEXT DEFAULT ''"),
        ("teachers", "default_access_days", "INTEGER DEFAULT 30"),
        ("teachers", "profile_photo", "TEXT DEFAULT ''"),
        ("student_unlocks", "expires_at", "TEXT DEFAULT ''"),
        ("student_unlocks", "student_name", "TEXT DEFAULT ''"),
        ("student_unlocks", "student_phone", "TEXT DEFAULT ''"),
        ("student_unlocks", "note", "TEXT DEFAULT ''"),
    ]:
        if pg:
            _exec(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {decl}")
        else:
            cols = [r["name"] for r in _exec(f"PRAGMA table_info({table})", (), "all")]
            if col not in cols:
                _exec(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
    pk = "SERIAL PRIMARY KEY" if pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
    _exec(f"""CREATE TABLE IF NOT EXISTS teacher_payment_requests (
        id {pk},
        teacher_id INTEGER NOT NULL,
        student_key TEXT NOT NULL,
        student_name TEXT DEFAULT '',
        student_phone TEXT DEFAULT '',
        payment_ref TEXT DEFAULT '',
        slip_image TEXT DEFAULT '',
        status TEXT DEFAULT 'pending',
        granted_days INTEGER DEFAULT 0,
        created_at {ts},
        reviewed_at TEXT DEFAULT ''
    )""")
    _exec("CREATE INDEX IF NOT EXISTS idx_tpr_teacher ON teacher_payment_requests (teacher_id, status)")
    used_col = "BOOLEAN NOT NULL DEFAULT FALSE" if pg else "INTEGER NOT NULL DEFAULT 0"
    _exec(f"""CREATE TABLE IF NOT EXISTS teacher_invites (
        id {pk},
        code TEXT UNIQUE NOT NULL,
        note TEXT DEFAULT '',
        used {used_col},
        used_by_email TEXT DEFAULT '',
        used_by_name TEXT DEFAULT '',
        created_at {ts},
        used_at TEXT DEFAULT ''
    )""")
    _exec(f"""CREATE TABLE IF NOT EXISTS past_papers (
        id {pk},
        file_id TEXT NOT NULL,
        file_unique_id TEXT UNIQUE NOT NULL,
        exam_level TEXT NOT NULL DEFAULT 'AL',
        subject TEXT NOT NULL DEFAULT 'Other',
        year TEXT NOT NULL DEFAULT 'Other',
        paper_type TEXT NOT NULL DEFAULT 'Past Paper',
        title TEXT NOT NULL,
        file_name TEXT NOT NULL DEFAULT '',
        created_at {ts}
    )""")
    _exec("CREATE INDEX IF NOT EXISTS idx_pp_lvl_sub ON past_papers (exam_level, subject, year)")
    _exec(f"""CREATE TABLE IF NOT EXISTS timing_question_bank (
        id {pk},
        cache_key TEXT NOT NULL,
        exam_level TEXT NOT NULL,
        subject TEXT NOT NULL,
        paper_type TEXT NOT NULL,
        paper_id INTEGER DEFAULT 0,
        lang TEXT NOT NULL DEFAULT 'si',
        q_num INTEGER NOT NULL DEFAULT 1,
        question TEXT NOT NULL,
        options_json TEXT NOT NULL DEFAULT '[]',
        correct_index INTEGER NOT NULL DEFAULT -1,
        marking_points TEXT NOT NULL DEFAULT '',
        recommended_sec INTEGER NOT NULL DEFAULT 144,
        source_label TEXT NOT NULL DEFAULT '',
        created_at {ts}
    )""")
    _exec("CREATE INDEX IF NOT EXISTS idx_tqb_lookup ON timing_question_bank (exam_level, subject, paper_type, lang, paper_id)")
    _exec("CREATE INDEX IF NOT EXISTS idx_tqb_key ON timing_question_bank (cache_key)")


def record_quiz_score(student_key: str, display_name: str, exam_level: str, subject: str,
                      topic: str, score: int, total: int) -> Dict[str, Any]:
    s_key = (student_key or "guest").strip()[:64]
    d_name = ((display_name or "Student").strip()[:40]) or "Student"
    today = _today()
    yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    prev = _exec("SELECT streak, last_day FROM users WHERE student_key = ?", (s_key,), "one")
    streak = 1
    if prev:
        cur_streak = int(prev.get("streak") or 0)
        last = prev.get("last_day") or ""
        if last == today:
            streak = max(cur_streak, 1)
        elif last == yesterday:
            streak = cur_streak + 1
    row = _exec(
        """INSERT INTO users (student_key, display_name, exam_level, total_correct, total_attempted, streak, last_day)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT (student_key) DO UPDATE SET
               display_name = EXCLUDED.display_name,
               total_correct = users.total_correct + EXCLUDED.total_correct,
               total_attempted = users.total_attempted + EXCLUDED.total_attempted,
               streak = EXCLUDED.streak,
               last_day = EXCLUDED.last_day
           RETURNING student_key, display_name, total_correct, total_attempted, streak, is_pro, pro_until""",
        (s_key, d_name, exam_level[:10], score, total, streak, today), "one",
    )
    _exec(
        "INSERT INTO quiz_attempts (student_key, exam_level, subject, topic, score, total) VALUES (?, ?, ?, ?, ?, ?)",
        (s_key, exam_level[:10], subject[:60], topic[:140], score, total),
    )
    row["is_pro"] = pro_active(row.get("is_pro"), row.get("pro_until"))
    row.pop("pro_until", None)
    return row


def get_leaderboard(limit: int = 20) -> List[Dict[str, Any]]:
    rows = _exec(
        """SELECT display_name, exam_level, total_correct, total_attempted, streak, is_pro, pro_until
           FROM users WHERE total_attempted > 0
           ORDER BY total_correct DESC, total_attempted ASC LIMIT ?""",
        (limit,), "all",
    )
    for r in rows:
        r["is_pro"] = pro_active(r.pop("is_pro"), r.pop("pro_until"))
    return rows


def get_student_status(student_key: str = "", sync_code: str = "") -> Dict[str, Any]:
    s_key = (student_key or "").strip()[:64]
    sc = (sync_code or "").strip().upper()[:32]
    if not s_key and not sc:
        return {"is_pro": False, "pro_until": "", "sync_code": "", "latest_request": None}
    user = None
    if s_key:
        user = _exec("SELECT student_key, is_pro, pro_until, sync_code FROM users WHERE student_key = ?", (s_key,), "one")
    if (not user or not pro_active(user.get("is_pro"), user.get("pro_until"))) and sc:
        u2 = _exec("SELECT student_key, is_pro, pro_until, sync_code FROM users WHERE UPPER(sync_code) = ? ORDER BY is_pro DESC, pro_until DESC LIMIT 1", (sc,), "one")
        if u2:
            user = u2
            if not s_key:
                s_key = u2.get("student_key") or ""
    req = _exec("SELECT id, status, created_at FROM pro_requests WHERE student_key = ? ORDER BY id DESC LIMIT 1", (s_key,), "one") if s_key else None
    active = bool(user) and pro_active(user["is_pro"], user["pro_until"])
    ai_used = get_ai_daily_used(s_key)
    return {
        "is_pro": active,
        "pro_until": (user["pro_until"] or "") if active and user else "",
        "sync_code": (user["sync_code"] or "") if user else "",
        "ai_used": ai_used,
        "ai_limit": None if active else FREE_DAILY_AI_LIMIT,
        "latest_request": {"id": req["id"], "status": req["status"], "created_at": _ts(req["created_at"])} if req else None,
    }


FREE_DAILY_AI_LIMIT = 20  # 20 calls x 5 MCQs = 100 MCQs/day


def link_student_sync_code(student_key: str, sync_code: str, display_name: str = "Student") -> None:
    s_key = (student_key or "").strip()[:64]
    sc = (sync_code or "").strip().upper()[:32]
    if not s_key or not sc:
        return
    _exec(
        """INSERT INTO users (student_key, display_name, sync_code) VALUES (?, ?, ?)
           ON CONFLICT (student_key) DO UPDATE SET sync_code = CASE WHEN COALESCE(users.sync_code, '') = '' THEN EXCLUDED.sync_code ELSE users.sync_code END""",
        (s_key, (display_name or "Student")[:40], sc),
    )


def get_ai_daily_used(student_key: str) -> int:
    s_key = (student_key or "").strip()[:64]
    if not s_key:
        return 0
    row = _exec("SELECT used_count FROM ai_daily_usage WHERE student_key = ? AND day = ?", (s_key, _today()), "one")
    return int(row["used_count"]) if row else 0


def consume_ai_quota(student_key: str) -> Dict[str, Any]:
    s_key = (student_key or "").strip()[:64]
    if not s_key:
        return {"allowed": True, "is_pro": False, "used": 0, "limit": FREE_DAILY_AI_LIMIT}
    user = _exec("SELECT is_pro, pro_until FROM users WHERE student_key = ?", (s_key,), "one")
    if user and pro_active(user["is_pro"], user["pro_until"]):
        return {"allowed": True, "is_pro": True, "used": 0, "limit": None}
    today = _today()
    used = get_ai_daily_used(s_key)
    if used >= FREE_DAILY_AI_LIMIT:
        return {"allowed": False, "is_pro": False, "used": used, "limit": FREE_DAILY_AI_LIMIT}
    _exec(
        """INSERT INTO ai_daily_usage (student_key, day, used_count) VALUES (?, ?, 1)
           ON CONFLICT (student_key, day) DO UPDATE SET used_count = ai_daily_usage.used_count + 1""",
        (s_key, today),
    )
    return {"allowed": True, "is_pro": False, "used": used + 1, "limit": FREE_DAILY_AI_LIMIT}


def approve_pro_request(req_id: int, days: int = PRO_DAYS) -> Optional[Dict[str, Any]]:
    """Approve a slip and grant/extend Pro. The user row is created when the
    student never took a quiz (older builds silently skipped that case)."""
    req = _exec("SELECT student_key, display_name FROM pro_requests WHERE id = ?", (req_id,), "one")
    if not req:
        return None
    s_key = req["student_key"]
    user = _exec("SELECT pro_until FROM users WHERE student_key = ?", (s_key,), "one")
    base = date.fromisoformat(_today())
    if user and user["pro_until"] and str(user["pro_until"]) > base.isoformat():
        base = date.fromisoformat(str(user["pro_until"]))  # renewing early keeps the remaining days
    until = (base + timedelta(days=days)).isoformat()
    _exec(
        """INSERT INTO users (student_key, display_name, is_pro, pro_until) VALUES (?, ?, ?, ?)
           ON CONFLICT (student_key) DO UPDATE SET is_pro = EXCLUDED.is_pro, pro_until = EXCLUDED.pro_until""",
        (s_key, (req["display_name"] or "Student")[:40], True, until),
    )
    _exec("UPDATE pro_requests SET status = 'approved' WHERE id = ?", (req_id,))
    return {"student_key": s_key, "pro_until": until}


def list_pro_requests_admin(limit: int = 80) -> List[Dict[str, Any]]:
    rows = _exec(
        """SELECT id, student_key, display_name, phone, note, status, created_at,
                  CASE WHEN slip_b64 IS NOT NULL AND slip_b64 != '' THEN 1 ELSE 0 END AS has_slip
           FROM pro_requests
           ORDER BY CASE WHEN status = 'pending' THEN 0 ELSE 1 END, id DESC
           LIMIT ?""",
        (limit,), "all",
    )
    for r in rows:
        r["created_at"] = _ts(r.get("created_at"))
        r["has_slip"] = bool(r.get("has_slip"))
    return rows


def get_pro_request_slip(req_id: int) -> Optional[str]:
    row = _exec("SELECT slip_b64 FROM pro_requests WHERE id = ?", (req_id,), "one")
    return row["slip_b64"] if row and row.get("slip_b64") else None


def list_active_pro_users(limit: int = 120) -> List[Dict[str, Any]]:
    rows = _exec(
        """SELECT student_key, COALESCE(sync_code, '') AS sync_code, display_name, exam_level,
                  is_pro, pro_until, total_correct, total_attempted, streak
           FROM users
           WHERE is_pro = ?
           ORDER BY pro_until DESC, id DESC LIMIT ?""",
        (True if is_postgres() else 1, int(limit)),
        "all",
    ) or []
    out = []
    for r in rows:
        if pro_active(r.get("is_pro"), r.get("pro_until")):
            r["is_pro"] = True
            out.append(r)
    return out


def revoke_pro_user(student_key: str) -> bool:
    s_key = (student_key or "").strip()[:64]
    if not s_key:
        return False
    row = _exec("SELECT student_key FROM users WHERE student_key = ?", (s_key,), "one")
    if not row:
        return False
    _exec("UPDATE users SET is_pro = ?, pro_until = '' WHERE student_key = ?", (False if is_postgres() else 0, s_key))
    return True


def grant_pro_user(student_key: str, days: int = PRO_DAYS) -> Optional[Dict[str, Any]]:
    s_key = (student_key or "").strip()[:64]
    if not s_key:
        return None
    user = _exec("SELECT pro_until, display_name FROM users WHERE student_key = ?", (s_key,), "one")
    base = date.fromisoformat(_today())
    if user and user.get("pro_until"):
        try:
            cur_end = date.fromisoformat(str(user["pro_until"])[:10])
            if cur_end > base:
                base = cur_end
        except ValueError:
            pass
    until = (base + timedelta(days=max(1, int(days)))).isoformat()
    name = (user.get("display_name") if user else "Student") or "Student"
    _exec(
        """INSERT INTO users (student_key, display_name, is_pro, pro_until) VALUES (?, ?, ?, ?)
           ON CONFLICT (student_key) DO UPDATE SET is_pro = EXCLUDED.is_pro, pro_until = EXCLUDED.pro_until""",
        (s_key, name[:40], True if is_postgres() else 1, until),
    )
    return {"student_key": s_key, "pro_until": until}


def reject_pro_request(req_id: int) -> bool:
    row = _exec("SELECT id FROM pro_requests WHERE id = ?", (req_id,), "one")
    if not row:
        return False
    _exec("UPDATE pro_requests SET status = 'rejected' WHERE id = ?", (req_id,))
    return True


# ---------------------------------------------------------------- teachers

def _teacher_public(row: Dict[str, Any]) -> Dict[str, Any]:
    try:
        subjects = json.loads(row.get("subjects") or "[]")
    except Exception:
        subjects = []
    return {
        "id": row["id"], "name": row["name"], "email": row["email"],
        "workspace_name": row.get("workspace_name") or "My Workspace",
        "subjects": subjects if isinstance(subjects, list) else [],
        "access_code": row.get("access_code") or "",
        "bank_details": row.get("bank_details") or "",
        "default_access_days": int(row.get("default_access_days") if row.get("default_access_days") is not None else 30),
        "profile_photo": row.get("profile_photo") or "",
    }


def create_teacher(name: str, email: str, password_hash: str) -> Dict[str, Any]:
    row = _exec(
        "INSERT INTO teachers (name, email, password_hash, access_code) VALUES (?, ?, ?, ?) RETURNING *",
        (name[:80], email.lower()[:180], password_hash, new_access_code()), "one",
    )
    return _teacher_public(row)


def get_teacher(teacher_id: int) -> Optional[Dict[str, Any]]:
    row = _exec("SELECT * FROM teachers WHERE id = ?", (teacher_id,), "one")
    return _teacher_public(row) if row else None


def get_teacher_by_code(code: str) -> Optional[Dict[str, Any]]:
    code = (code or "").strip().upper()
    if not code:
        return None
    row = _exec("SELECT * FROM teachers WHERE access_code = ?", (code,), "one")
    return _teacher_public(row) if row else None


def update_teacher(teacher_id: int, name: str, workspace_name: str, subjects: str,
                   bank_details: Optional[str] = None, default_access_days: Optional[int] = None,
                   profile_photo: Optional[str] = None) -> Optional[Dict[str, Any]]:
    cur = get_teacher(teacher_id) or {}
    bd = (bank_details if bank_details is not None else cur.get("bank_details") or "")[:1000]
    dd = int(default_access_days if default_access_days is not None else cur.get("default_access_days", 30))
    dd = max(0, min(3650, dd))
    pp = (profile_photo if profile_photo is not None else cur.get("profile_photo") or "")[:400000]
    _exec(
        "UPDATE teachers SET name = ?, workspace_name = ?, subjects = ?, bank_details = ?, default_access_days = ?, profile_photo = ? WHERE id = ?",
        (name[:80], workspace_name[:100], subjects[:1000], bd, dd, pp, teacher_id),
    )
    return get_teacher(teacher_id)


def list_public_teachers() -> List[Dict[str, Any]]:
    sql = (
        """SELECT t.id, t.name, t.workspace_name, t.subjects, t.bank_details, t.default_access_days, t.profile_photo,
                  COUNT(l.id) AS total_lessons,
                  COALESCE(SUM(CASE WHEN l.is_free THEN 1 ELSE 0 END), 0) AS free_lessons,
                  COALESCE(SUM(CASE WHEN l.is_free THEN 0 ELSE 1 END), 0) AS paid_lessons
           FROM teachers t LEFT JOIN lessons l ON l.teacher_id = t.id
           GROUP BY t.id ORDER BY total_lessons DESC, t.id ASC"""
        if is_postgres() else
        """SELECT t.id, t.name, t.workspace_name, t.subjects, t.bank_details, t.default_access_days, t.profile_photo,
                  COUNT(l.id) AS total_lessons,
                  COALESCE(SUM(CASE WHEN l.is_free = 1 THEN 1 ELSE 0 END), 0) AS free_lessons,
                  COALESCE(SUM(CASE WHEN l.is_free = 0 THEN 1 ELSE 0 END), 0) AS paid_lessons
           FROM teachers t LEFT JOIN lessons l ON l.teacher_id = t.id
           GROUP BY t.id ORDER BY total_lessons DESC, t.id ASC"""
    )
    rows = _exec(sql, (), "all")
    out = []
    for r in rows:
        try:
            subs = json.loads(r.get("subjects") or "[]")
            if not isinstance(subs, list):
                subs = []
        except Exception:
            subs = []
        out.append({
            "id": int(r["id"]),
            "name": r.get("name") or "",
            "workspace_name": r.get("workspace_name") or "",
            "subjects": subs,
            "bank_details": r.get("bank_details") or "",
            "default_access_days": int(r.get("default_access_days") if r.get("default_access_days") is not None else 30),
            "profile_photo": r.get("profile_photo") or "",
            "total_lessons": int(r.get("total_lessons") or 0),
            "free_lessons": int(r.get("free_lessons") or 0),
            "paid_lessons": int(r.get("paid_lessons") or 0),
        })
    return out


def set_teacher_password(teacher_id: int, password_hash: str) -> None:
    _exec("UPDATE teachers SET password_hash = ? WHERE id = ?", (password_hash, teacher_id))


def regenerate_access_code(teacher_id: int) -> str:
    code = new_access_code()
    _exec("UPDATE teachers SET access_code = ? WHERE id = ?", (code, teacher_id))
    # old code is dead, so students who used it lose access until they enter the new one
    _exec("DELETE FROM student_unlocks WHERE teacher_id = ?", (teacher_id,))
    return code


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _calc_expiry_iso(days: int, current_exp: str = "") -> str:
    days = int(days or 0)
    if days <= 0:
        return ""  # lifetime
    now = datetime.now(timezone.utc)
    base = now
    if current_exp:
        try:
            parsed = datetime.fromisoformat(current_exp.replace("Z", "+00:00"))
            if parsed > now:
                base = parsed
        except Exception:
            pass
    return (base + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _is_expiry_active(exp: str) -> bool:
    exp = (exp or "").strip()
    if not exp:
        return True
    try:
        return datetime.fromisoformat(exp.replace("Z", "+00:00")) > datetime.now(timezone.utc)
    except Exception:
        return True


def grant_student_access(student_key: str, teacher_id: int, days: int = 30,
                         student_name: str = "", student_phone: str = "", note: str = "", extend: bool = False) -> str:
    s_key = (student_key or "").strip()[:64]
    if not s_key:
        return ""
    cur_row = _exec("SELECT expires_at, student_name, student_phone, note FROM student_unlocks WHERE student_key = ? AND teacher_id = ?",
                    (s_key, teacher_id), "one")
    cur_exp = (cur_row.get("expires_at") or "") if (cur_row and extend) else ""
    exp = _calc_expiry_iso(days, cur_exp)
    s_name = (student_name or (cur_row.get("student_name") if cur_row else "") or "")[:80]
    s_phone = (student_phone or (cur_row.get("student_phone") if cur_row else "") or "")[:40]
    s_note = (note or (cur_row.get("note") if cur_row else "") or "")[:200]
    _exec(
        """INSERT INTO student_unlocks (student_key, teacher_id, expires_at, student_name, student_phone, note)
           VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT (student_key, teacher_id) DO UPDATE SET
               expires_at = EXCLUDED.expires_at,
               student_name = CASE WHEN EXCLUDED.student_name <> '' THEN EXCLUDED.student_name ELSE student_unlocks.student_name END,
               student_phone = CASE WHEN EXCLUDED.student_phone <> '' THEN EXCLUDED.student_phone ELSE student_unlocks.student_phone END,
               note = CASE WHEN EXCLUDED.note <> '' THEN EXCLUDED.note ELSE student_unlocks.note END""",
        (s_key, teacher_id, exp, s_name, s_phone, s_note),
    )
    return exp


def add_unlock(student_key: str, teacher_id: int, days: int = 0) -> None:
    grant_student_access(student_key, teacher_id, days=days, note="Unlock code")


def revoke_student_access(student_key: str, teacher_id: int) -> bool:
    return bool(_exec("DELETE FROM student_unlocks WHERE student_key = ? AND teacher_id = ?",
                      ((student_key or "").strip()[:64], teacher_id)))


def unlocked_teacher_map(student_key: str) -> Dict[int, str]:
    s_key = (student_key or "").strip()[:64]
    if not s_key:
        return {}
    rows = _exec("SELECT teacher_id, expires_at FROM student_unlocks WHERE student_key = ?", (s_key,), "all")
    out: Dict[int, str] = {}
    for r in rows:
        exp = (r.get("expires_at") or "").strip()
        if _is_expiry_active(exp):
            out[int(r["teacher_id"])] = exp
    return out


def unlocked_teacher_ids(student_key: str) -> set:
    return set(unlocked_teacher_map(student_key).keys())


def create_teacher_payment_request(teacher_id: int, student_key: str, student_name: str,
                                   student_phone: str, payment_ref: str, slip_image: str = "") -> int:
    s_key = (student_key or "").strip()[:64]
    if is_postgres():
        row = _exec(
            """INSERT INTO teacher_payment_requests (teacher_id, student_key, student_name, student_phone, payment_ref, slip_image, status)
               VALUES (?, ?, ?, ?, ?, ?, 'pending') RETURNING id""",
            (teacher_id, s_key, student_name[:80], student_phone[:40], payment_ref[:240], slip_image[:1500000]), "one",
        )
        return int(row["id"])
    conn = _sqlite_conn()
    try:
        cur = conn.execute(
            """INSERT INTO teacher_payment_requests (teacher_id, student_key, student_name, student_phone, payment_ref, slip_image, status)
               VALUES (?, ?, ?, ?, ?, ?, 'pending')""",
            (teacher_id, s_key, student_name[:80], student_phone[:40], payment_ref[:240], slip_image[:1500000]),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def pending_teacher_ids(student_key: str) -> set:
    s_key = (student_key or "").strip()[:64]
    if not s_key:
        return set()
    rows = _exec("SELECT DISTINCT teacher_id FROM teacher_payment_requests WHERE student_key = ? AND status = 'pending'", (s_key,), "all")
    return {int(r["teacher_id"]) for r in rows}


def list_teacher_payment_requests(teacher_id: int, limit: int = 80) -> List[Dict[str, Any]]:
    rows = _exec(
        """SELECT id, teacher_id, student_key, student_name, student_phone, payment_ref, slip_image, status, granted_days, created_at, reviewed_at
           FROM teacher_payment_requests WHERE teacher_id = ?
           ORDER BY CASE WHEN status = 'pending' THEN 0 ELSE 1 END, id DESC LIMIT ?""",
        (teacher_id, limit), "all",
    )
    for r in rows:
        r["created_at"] = _ts(r.get("created_at"))
    return rows


def review_teacher_payment_request(req_id: int, teacher_id: int, approve: bool, days: int = 30) -> Optional[Dict[str, Any]]:
    req = _exec("SELECT * FROM teacher_payment_requests WHERE id = ? AND teacher_id = ?", (req_id, teacher_id), "one")
    if not req:
        return None
    status = "approved" if approve else "rejected"
    days = max(0, min(3650, int(days or 0))) if approve else 0
    _exec("UPDATE teacher_payment_requests SET status = ?, granted_days = ?, reviewed_at = ? WHERE id = ?",
          (status, days, _utc_now_iso(), req_id))
    expires_at = ""
    if approve:
        expires_at = grant_student_access(
            req["student_key"], teacher_id, days=days,
            student_name=req.get("student_name") or "",
            student_phone=req.get("student_phone") or "",
            note=f"Bank Ref: {req.get('payment_ref') or ''}",
            extend=True,
        )
    return {"id": req_id, "status": status, "granted_days": days, "expires_at": expires_at, "student_key": req["student_key"]}


def list_teacher_active_students(teacher_id: int) -> List[Dict[str, Any]]:
    rows = _exec(
        """SELECT student_key, student_name, student_phone, note, expires_at, created_at
           FROM student_unlocks WHERE teacher_id = ? ORDER BY created_at DESC""",
        (teacher_id,), "all",
    )
    now = datetime.now(timezone.utc)
    out = []
    for r in rows:
        exp = (r.get("expires_at") or "").strip()
        active = True
        days_left = None
        if exp:
            try:
                dt = datetime.fromisoformat(exp.replace("Z", "+00:00"))
                diff = (dt - now).total_seconds()
                active = diff > 0
                days_left = max(0, int((diff + 86399) // 86400)) if active else 0
            except Exception:
                pass
        out.append({
            "student_key": r["student_key"],
            "student_name": r.get("student_name") or "",
            "student_phone": r.get("student_phone") or "",
            "note": r.get("note") or "",
            "expires_at": exp,
            "active": active,
            "days_left": days_left,
            "created_at": _ts(r.get("created_at")),
        })
    return out


def teacher_stats(teacher_id: int) -> Dict[str, int]:
    r = _exec(
        """SELECT COUNT(*) AS lessons,
                  COALESCE(SUM(views), 0) AS views,
                  COALESCE(SUM(CASE WHEN is_free THEN 0 ELSE 1 END), 0) AS paid
           FROM lessons WHERE teacher_id = ?""" if is_postgres() else
        """SELECT COUNT(*) AS lessons,
                  COALESCE(SUM(views), 0) AS views,
                  COALESCE(SUM(CASE WHEN is_free = 1 THEN 0 ELSE 1 END), 0) AS paid
           FROM lessons WHERE teacher_id = ?""",
        (teacher_id,), "one",
    )
    lessons, paid = int(r["lessons"]), int(r["paid"])
    active_cnt = sum(1 for s in list_teacher_active_students(teacher_id) if s["active"])
    pend = _exec("SELECT COUNT(*) AS n FROM teacher_payment_requests WHERE teacher_id = ? AND status = 'pending'", (teacher_id,), "one")
    return {"lessons": lessons, "paid": paid, "free": lessons - paid, "views": int(r["views"]),
            "unlocked_students": active_cnt, "pending_payments": int((pend or {}).get("n") or 0)}


# ---------------------------------------------------------------- lessons

_LESSON_SELECT = """SELECT l.id, l.teacher_id,
        COALESCE(NULLIF(t.name, ''), l.teacher_name) AS teacher_name,
        t.workspace_name AS workspace_name, t.bank_details AS bank_details,
        l.exam_level, l.subject, l.topic, l.title, l.description, l.source_type, l.video_url,
        l.ai_summary, l.views, l.created_at, l.is_free, l.price_label
    FROM lessons l LEFT JOIN teachers t ON t.id = l.teacher_id"""


def _norm_lesson(r: Dict[str, Any]) -> Dict[str, Any]:
    r["is_free"] = bool(r["is_free"])
    r["created_at"] = _ts(r["created_at"])
    r["price_label"] = r.get("price_label") or ""
    return r


def list_lessons(exam_level: str = "", subject: str = "", limit: int = 60) -> List[Dict[str, Any]]:
    clauses, params = [], []
    if exam_level.strip():
        clauses.append("l.exam_level = ?")
        params.append(exam_level.strip())
    if subject.strip():
        clauses.append("l.subject = ?")
        params.append(subject.strip())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = _exec(f"{_LESSON_SELECT} {where} ORDER BY l.id DESC LIMIT ?", params + [limit], "all")
    return [_norm_lesson(r) for r in rows]


def list_teacher_lessons(teacher_id: int) -> List[Dict[str, Any]]:
    rows = _exec(f"{_LESSON_SELECT} WHERE l.teacher_id = ? ORDER BY l.id DESC", (teacher_id,), "all")
    return [_norm_lesson(r) for r in rows]


_EDITABLE = {"title": 140, "description": 600, "topic": 120, "subject": 60, "exam_level": 10,
             "video_url": 400, "price_label": 60}


def update_lesson_fields(lesson_id: int, teacher_id: int, fields: Dict[str, Any]) -> bool:
    sets, params = [], []
    for key, limit in _EDITABLE.items():  # whitelist: column names never come from the client
        if fields.get(key) is not None:
            sets.append(f"{key} = ?")
            params.append(str(fields[key])[:limit])
    if fields.get("is_free") is not None:
        sets.append("is_free = ?")
        params.append(bool(fields["is_free"]) if is_postgres() else int(bool(fields["is_free"])))
    if not sets:
        return False
    return _exec(f"UPDATE lessons SET {', '.join(sets)} WHERE id = ? AND teacher_id = ?",
                 params + [lesson_id, teacher_id]) > 0


def bulk_update_access(teacher_id: int, is_free: bool, ids: Optional[List[int]] = None,
                       subject: str = "", exam_level: str = "") -> int:
    clauses, params = ["teacher_id = ?"], [teacher_id]
    if ids:
        clauses.append(f"id IN ({', '.join('?' for _ in ids)})")
        params.extend(ids)
    if subject:
        clauses.append("subject = ?")
        params.append(subject)
    if exam_level:
        clauses.append("exam_level = ?")
        params.append(exam_level)
    val = bool(is_free) if is_postgres() else int(bool(is_free))
    return _exec(f"UPDATE lessons SET is_free = ? WHERE {' AND '.join(clauses)}", [val] + params)


# ---------------------------------------------------------------- Cloudflare R2 tutorial files
def create_teacher_tutorial(lesson_id: int, teacher_id: int, title: str, filename: str, object_key: str, content_type: str, size_bytes: int) -> int:
    row = _exec("INSERT INTO teacher_tutorials (lesson_id, teacher_id, title, filename, object_key, content_type, size_bytes) VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id", (lesson_id, teacher_id, title[:140], filename[:240], object_key[:500], content_type[:120], int(size_bytes)), "one")
    if row and row.get("id") is not None:
        return int(row["id"])
    row = _exec("SELECT id FROM teacher_tutorials WHERE object_key = ?", (object_key,), "one")
    return int(row["id"])

def list_teacher_tutorials(teacher_id: int):
    return _exec("SELECT tt.id, tt.lesson_id, tt.title, tt.filename, tt.content_type, tt.size_bytes, tt.created_at, l.title AS lesson_title FROM teacher_tutorials tt JOIN lessons l ON l.id = tt.lesson_id WHERE tt.teacher_id = ? ORDER BY tt.id DESC", (teacher_id,), "all")

def list_lesson_tutorials(lesson_id: int):
    return _exec("SELECT id, lesson_id, teacher_id, title, filename, object_key, content_type, size_bytes FROM teacher_tutorials WHERE lesson_id = ? ORDER BY id DESC", (lesson_id,), "all")

def get_teacher_tutorial(tutorial_id: int):
    return _exec("SELECT * FROM teacher_tutorials WHERE id = ?", (tutorial_id,), "one")

def delete_teacher_tutorial(tutorial_id: int, teacher_id: int):
    return _exec("DELETE FROM teacher_tutorials WHERE id = ? AND teacher_id = ?", (tutorial_id, teacher_id)) > 0


# ---------------------------------------------------------------- Admin: 1-Time Teacher Invites & Student ID Lookup
def _gen_invite_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "TCH-" + "".join(secrets.choice(alphabet) for _ in range(6))


def create_teacher_invite(note: str = "") -> Dict[str, Any]:
    code = _gen_invite_code()
    _exec("INSERT INTO teacher_invites (code, note) VALUES (?, ?)", (code, (note or "").strip()[:120]))
    row = _exec("SELECT * FROM teacher_invites WHERE code = ?", (code,), "one")
    return dict(row) if row else {"code": code, "note": note, "used": False}


def list_teacher_invites(limit: int = 80) -> List[Dict[str, Any]]:
    rows = _exec("SELECT * FROM teacher_invites ORDER BY id DESC LIMIT ?", (int(limit),), "all") or []
    out = []
    for r in rows:
        d = dict(r)
        d["used"] = bool(d.get("used"))
        out.append(d)
    return out


def delete_teacher_invite(invite_id: int) -> bool:
    if is_postgres():
        return _exec("DELETE FROM teacher_invites WHERE id = ? AND used = FALSE", (int(invite_id),)) > 0
    return _exec("DELETE FROM teacher_invites WHERE id = ? AND used = 0", (int(invite_id),)) > 0


def has_unused_teacher_invite(code: str) -> bool:
    c = (code or "").strip().upper()
    if not c:
        return False
    if is_postgres():
        row = _exec("SELECT id FROM teacher_invites WHERE UPPER(code) = ? AND used = FALSE", (c,), "one")
    else:
        row = _exec("SELECT id FROM teacher_invites WHERE UPPER(code) = ? AND used = 0", (c,), "one")
    return bool(row)


def consume_teacher_invite(code: str, email: str, name: str) -> bool:
    c = (code or "").strip().upper()
    if not c:
        return False
    now = _utc_now_iso()
    if is_postgres():
        n = _exec(
            "UPDATE teacher_invites SET used = TRUE, used_by_email = ?, used_by_name = ?, used_at = ? WHERE UPPER(code) = ? AND used = FALSE",
            ((email or "").strip().lower()[:140], (name or "").strip()[:100], now, c),
        )
    else:
        n = _exec(
            "UPDATE teacher_invites SET used = 1, used_by_email = ?, used_by_name = ?, used_at = ? WHERE UPPER(code) = ? AND used = 0",
            ((email or "").strip().lower()[:140], (name or "").strip()[:100], now, c),
        )
    return n > 0


def list_students_admin(q: str = "", limit: int = 120) -> List[Dict[str, Any]]:
    qs = (q or "").strip().lower()
    if qs:
        like = f"%{qs}%"
        rows = _exec(
            """SELECT student_key, COALESCE(sync_code, '') AS sync_code, display_name, exam_level,
                      is_pro, pro_until, total_correct, total_attempted, streak, last_day, created_at
               FROM users
               WHERE LOWER(student_key) LIKE ? OR LOWER(COALESCE(sync_code, '')) LIKE ? OR LOWER(display_name) LIKE ?
               ORDER BY id DESC LIMIT ?""",
            (like, like, like, int(limit)),
            "all",
        ) or []
    else:
        rows = _exec(
            """SELECT student_key, COALESCE(sync_code, '') AS sync_code, display_name, exam_level,
                      is_pro, pro_until, total_correct, total_attempted, streak, last_day, created_at
               FROM users ORDER BY id DESC LIMIT ?""",
            (int(limit),),
            "all",
        ) or []
    tg_rows = _exec("SELECT DISTINCT UPPER(COALESCE(sync_code, '')) AS sc, tg_user_id FROM bot_feed WHERE COALESCE(sync_code, '') != '' AND COALESCE(tg_user_id, '') != ''", (), "all") or []
    tg_map = {r["sc"]: r["tg_user_id"] for r in tg_rows if r.get("sc")}
    out = []
    for r in rows:
        d = dict(r)
        sc = (d.get("sync_code") or "").strip().upper()
        d["sync_code"] = sc
        d["tg_user_id"] = tg_map.get(sc, "")
        d["is_pro"] = pro_active(d.get("is_pro"), d.get("pro_until"))
        d["created_at"] = _ts(d.get("created_at"))
        out.append(d)
    return out


def list_teachers_admin(limit: int = 100) -> List[Dict[str, Any]]:
    rows = _exec(
        "SELECT id, name, email, COALESCE(workspace_name, '') AS workspace_name, COALESCE(subjects, '[]') AS subjects, created_at FROM teachers ORDER BY id DESC LIMIT ?",
        (int(limit),),
        "all",
    ) or []
    out = []
    for r in rows:
        d = dict(r)
        d["created_at"] = _ts(d.get("created_at"))
        out.append(d)
    return out


def upsert_past_papers_batch(items: List[Dict[str, Any]]) -> int:
    n = 0
    for it in items or []:
        fuid = str(it.get("file_unique_id") or "").strip()[:128]
        fid = str(it.get("file_id") or "").strip()[:256]
        if not fuid or not fid:
            continue
        lvl = (str(it.get("exam_level") or "AL").strip().upper())[:10]
        if lvl not in {"AL", "OL"}:
            lvl = "AL"
        sub = (str(it.get("subject") or "Other").strip())[:50] or "Other"
        yr = (str(it.get("year") or "Other").strip())[:20] or "Other"
        pt = (str(it.get("paper_type") or "Past Paper").strip())[:40] or "Past Paper"
        title = (str(it.get("title") or it.get("file_name") or "Past Paper").strip())[:160]
        fname = (str(it.get("file_name") or "").strip())[:200]
        existing = _exec("SELECT id FROM past_papers WHERE file_unique_id = ?", (fuid,), "one")
        if existing:
            _exec(
                "UPDATE past_papers SET file_id=?, exam_level=?, subject=?, year=?, paper_type=?, title=?, file_name=? WHERE file_unique_id=?",
                (fid, lvl, sub, yr, pt, title, fname, fuid),
            )
        else:
            _exec(
                "INSERT INTO past_papers (file_id, file_unique_id, exam_level, subject, year, paper_type, title, file_name) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (fid, fuid, lvl, sub, yr, pt, title, fname),
            )
        n += 1
    return n


def list_past_papers(exam_level: str = "", subject: str = "", year: str = "", q: str = "", limit: int = 500) -> Dict[str, Any]:
    wp = []
    pr: List[Any] = []
    if exam_level and exam_level.upper() in {"AL", "OL"}:
        wp.append("UPPER(exam_level) = ?")
        pr.append(exam_level.upper())
    if subject and subject.upper() != "ALL":
        wp.append("subject = ?")
        pr.append(subject)
    if year and year.upper() != "ALL":
        wp.append("year = ?")
        pr.append(year)
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        wp.append("(LOWER(title) LIKE ? OR LOWER(subject) LIKE ? OR LOWER(year) LIKE ? OR LOWER(file_name) LIKE ?)")
        pr.extend([like, like, like, like])
    wsql = ("WHERE " + " AND ".join(wp)) if wp else ""
    rows = _exec(
        f"SELECT id, exam_level, subject, year, paper_type, title, file_name FROM past_papers {wsql} ORDER BY year DESC, subject ASC, id DESC LIMIT ?",
        tuple(pr) + (int(limit),),
        "all",
    ) or []
    # Also return distinct subjects & years for the current exam_level
    sw = "WHERE UPPER(exam_level) = ?" if (exam_level and exam_level.upper() in {"AL", "OL"}) else ""
    sp = (exam_level.upper(),) if sw else ()
    subs = [r["subject"] for r in (_exec(f"SELECT DISTINCT subject FROM past_papers {sw} ORDER BY subject ASC", sp, "all") or [])]
    yrs = [r["year"] for r in (_exec(f"SELECT DISTINCT year FROM past_papers {sw} ORDER BY year DESC", sp, "all") or [])]
    return {"papers": [dict(r) for r in rows], "subjects": subs, "years": yrs}


def get_past_paper_by_id(pid: int) -> Optional[Dict[str, Any]]:
    row = _exec("SELECT * FROM past_papers WHERE id = ?", (int(pid),), "one")
    return dict(row) if row else None


def get_timing_questions(exam_level: str, subject: str, paper_type: str, lang: str = "si",
                         paper_id: Optional[int] = None, limit: int = 25) -> List[Dict[str, Any]]:
    pid = int(paper_id or 0)
    if pid > 0:
        rows = _exec(
            "SELECT * FROM timing_question_bank WHERE paper_id = ? AND paper_type = ? AND lang = ? ORDER BY q_num ASC, id ASC LIMIT ?",
            (pid, paper_type, lang, limit),
            "all",
        ) or []
    else:
        rows = _exec(
            "SELECT * FROM timing_question_bank WHERE exam_level = ? AND subject = ? AND paper_type = ? AND lang = ? ORDER BY RANDOM() LIMIT ?",
            (exam_level, subject, paper_type, lang, limit),
            "all",
        ) or []
    out: List[Dict[str, Any]] = []
    for r in rows:
        try:
            opts = json.loads(r.get("options_json") or "[]")
            if not isinstance(opts, list):
                opts = []
        except Exception:
            opts = []
        out.append({
            "id": r.get("id"),
            "q_num": int(r.get("q_num") or (len(out) + 1)),
            "question": r.get("question") or "",
            "options": opts,
            "correct_index": int(r.get("correct_index") if r.get("correct_index") is not None else -1),
            "marking_points": r.get("marking_points") or "",
            "recommended_sec": int(r.get("recommended_sec") or 144),
            "source_label": r.get("source_label") or "",
        })
    return out


def save_timing_questions(exam_level: str, subject: str, paper_type: str, lang: str,
                          paper_id: Optional[int], source_label: str, questions: List[Dict[str, Any]]) -> int:
    pid = int(paper_id or 0)
    cache_key = f"pdf:{pid}:{paper_type}:{lang}" if pid > 0 else f"ai:{exam_level}:{subject}:{paper_type}:{lang}"
    existing_rows = _exec(
        "SELECT question FROM timing_question_bank WHERE cache_key = ?",
        (cache_key,),
        "all",
    ) or []
    seen = {((r.get("question") or "").strip()[:160].lower()) for r in existing_rows}
    saved = 0
    for idx, q in enumerate(questions or [], 1):
        q_text = (q.get("question") or "").strip()
        if not q_text:
            continue
        sig = q_text[:160].lower()
        if sig in seen:
            continue
        seen.add(sig)
        opts = q.get("options") if isinstance(q.get("options"), list) else []
        try:
            cidx = int(q.get("correct_index", -1))
        except Exception:
            cidx = -1
        try:
            rsec = int(q.get("recommended_sec", 144))
        except Exception:
            rsec = 144
        _exec(
            "INSERT INTO timing_question_bank (cache_key, exam_level, subject, paper_type, paper_id, lang, q_num, question, options_json, correct_index, marking_points, recommended_sec, source_label) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                cache_key,
                exam_level,
                subject,
                paper_type,
                pid,
                lang,
                int(q.get("q_num") or idx),
                q_text,
                json.dumps(opts, ensure_ascii=False),
                cidx,
                (q.get("marking_points") or "").strip(),
                rsec,
                (source_label or "").strip()[:180],
            ),
        )
        saved += 1
    return saved


# ---------------------------------------------------------------- topical walkthroughs

def upsert_walkthroughs(items: List[Dict[str, Any]]) -> int:
    saved = 0
    for it in (items or []):
        wid = str(it.get("id") or "").strip()[:80]
        if not wid or not it.get("question") or not it.get("subject"):
            continue
        _exec(
            """INSERT INTO topical_walkthroughs (id, exam_level, subject, topic, type, data_json)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT (id) DO UPDATE SET data_json = EXCLUDED.data_json, topic = EXCLUDED.topic""",
            (
                wid,
                str(it.get("exam_level") or "AL").upper()[:10],
                str(it.get("subject") or "Physics")[:60],
                str(it.get("topic") or "")[:120],
                str(it.get("type") or "mcq").lower()[:20],
                json.dumps(it, ensure_ascii=False),
            ),
        )
        saved += 1
    return saved


def list_walkthroughs(subject: str = "", wtype: str = "", limit: int = 300) -> List[Dict[str, Any]]:
    clauses, params = [], []
    if subject.strip():
        clauses.append("LOWER(subject) = LOWER(?)")
        params.append(subject.strip())
    if wtype.strip():
        clauses.append("LOWER(type) = LOWER(?)")
        params.append(wtype.strip())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = _exec(
        f"SELECT data_json FROM topical_walkthroughs {where} ORDER BY created_at DESC LIMIT ?",
        tuple(params + [int(limit)]),
        "all",
    ) or []
    out = []
    for r in rows:
        try:
            out.append(json.loads(r["data_json"]))
        except Exception:
            pass
    return out

def clear_walkthroughs() -> int:
    row = _exec('SELECT COUNT(*) AS cnt FROM topical_walkthroughs', fetch='one')
    cnt = int((row or {}).get('cnt') or 0)
    _exec('DELETE FROM topical_walkthroughs')
    return cnt


def list_walkthrough_done(student_key: str) -> List[str]:
    sk = str(student_key or "").strip()[:120]
    if not sk:
        return []
    rows = _exec(
        "SELECT question_id FROM walkthrough_done WHERE student_key = ?",
        (sk,),
        fetch="all",
    ) or []
    return [r["question_id"] for r in rows if r and r.get("question_id")]


def set_walkthrough_done(student_key: str, question_id: str, done: bool) -> bool:
    sk = str(student_key or "").strip()[:120]
    qid = str(question_id or "").strip()[:120]
    if not sk or not qid:
        return False
    if done:
        _exec(
            """INSERT INTO walkthrough_done (student_key, question_id)
               VALUES (?, ?)
               ON CONFLICT (student_key, question_id) DO NOTHING""",
            (sk, qid),
        )
    else:
        _exec(
            "DELETE FROM walkthrough_done WHERE student_key = ? AND question_id = ?",
            (sk, qid),
        )
    return True


# ---------------- STUDENT PERSONAL STATE CLOUD SYNC ----------------

def _ensure_student_state_table(cur_or_conn, pg: bool) -> None:
    if pg:
        cur_or_conn.execute("""
            CREATE TABLE IF NOT EXISTS student_state (
                student_key TEXT PRIMARY KEY,
                state_json TEXT NOT NULL DEFAULT '{}',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
    else:
        cur_or_conn.execute("""
            CREATE TABLE IF NOT EXISTS student_state (
                student_key TEXT PRIMARY KEY,
                state_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)


def save_student_state(student_key: str, state_json: str) -> None:
    sk = (student_key or "").strip()[:64]
    if not sk:
        return
    sj = (state_json or "{}")[:400000]  # cap 400 KB safely
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                _ensure_student_state_table(cur, True)
                cur.execute("""
                    INSERT INTO student_state (student_key, state_json, updated_at)
                    VALUES (%s, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (student_key) DO UPDATE SET
                        state_json = EXCLUDED.state_json,
                        updated_at = CURRENT_TIMESTAMP;
                """, (sk, sj))
    else:
        conn = _sqlite_conn()
        _ensure_student_state_table(conn, False)
        conn.execute("""
            INSERT INTO student_state (student_key, state_json, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(student_key) DO UPDATE SET
                state_json = excluded.state_json,
                updated_at = CURRENT_TIMESTAMP;
        """, (sk, sj))
        conn.commit()
        conn.close()


def get_student_state(student_key: str) -> Dict[str, Any]:
    sk = (student_key or "").strip()[:64]
    if not sk:
        return {"found": False, "state": {}}
    import json as _json
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                _ensure_student_state_table(cur, True)
                cur.execute("SELECT state_json, updated_at FROM student_state WHERE student_key = %s LIMIT 1;", (sk,))
                row = cur.fetchone()
                if not row:
                    return {"found": False, "state": {}}
                try:
                    return {"found": True, "state": _json.loads(row["state_json"] or "{}"), "updated_at": str(row["updated_at"])}
                except Exception:
                    return {"found": False, "state": {}}
    else:
        conn = _sqlite_conn()
        _ensure_student_state_table(conn, False)
        row = conn.execute("SELECT state_json, updated_at FROM student_state WHERE student_key = ? LIMIT 1;", (sk,)).fetchone()
        conn.close()
        if not row:
            return {"found": False, "state": {}}
        try:
            return {"found": True, "state": _json.loads(row[0] or "{}"), "updated_at": str(row[1])}
        except Exception:
            return {"found": False, "state": {}}
