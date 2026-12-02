import json
import os
import sqlite3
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


def record_quiz_score(student_key: str, display_name: str, exam_level: str, subject: str, topic: str, score: int, total: int) -> Dict[str, Any]:
    s_key = (student_key or "guest").strip()[:64]
    d_name = (display_name or "Student").strip()[:40]
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO users (student_key, display_name, exam_level, total_correct, total_attempted, streak)
                    VALUES (%s, %s, %s, %s, %s, 1)
                    ON CONFLICT (student_key) DO UPDATE SET
                        display_name = EXCLUDED.display_name,
                        total_correct = users.total_correct + EXCLUDED.total_correct,
                        total_attempted = users.total_attempted + EXCLUDED.total_attempted,
                        streak = users.streak + 1
                    RETURNING student_key, display_name, total_correct, total_attempted, streak, is_pro;
                """, (s_key, d_name, exam_level, score, total))
                u = dict(cur.fetchone())
                cur.execute("""
                    INSERT INTO quiz_attempts (student_key, exam_level, subject, topic, score, total)
                    VALUES (%s, %s, %s, %s, %s, %s);
                """, (s_key, exam_level, subject, topic, score, total))
                return u
    else:
        conn = _sqlite_conn()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO users (student_key, display_name, exam_level, total_correct, total_attempted, streak)
            VALUES (?, ?, ?, ?, ?, 1)
            ON CONFLICT(student_key) DO UPDATE SET
                display_name = excluded.display_name,
                total_correct = total_correct + excluded.total_correct,
                total_attempted = total_attempted + excluded.total_attempted,
                streak = streak + 1;
        """, (s_key, d_name, exam_level, score, total))
        cur.execute("""
            INSERT INTO quiz_attempts (student_key, exam_level, subject, topic, score, total)
            VALUES (?, ?, ?, ?, ?, ?);
        """, (s_key, exam_level, subject, topic, score, total))
        conn.commit()
        row = dict(cur.execute("SELECT student_key, display_name, total_correct, total_attempted, streak, is_pro FROM users WHERE student_key = ?", (s_key,)).fetchone())
        conn.close()
        return row


def get_leaderboard(limit: int = 20) -> List[Dict[str, Any]]:
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT display_name, exam_level, total_correct, total_attempted, streak, is_pro
                    FROM users
                    WHERE total_attempted > 0
                    ORDER BY total_correct DESC, total_attempted ASC
                    LIMIT %s;
                """, (limit,))
                return [dict(r) for r in cur.fetchall()]
    else:
        conn = _sqlite_conn()
        rows = [dict(r) for r in conn.execute("""
            SELECT display_name, exam_level, total_correct, total_attempted, streak, is_pro
            FROM users WHERE total_attempted > 0
            ORDER BY total_correct DESC, total_attempted ASC LIMIT ?;
        """, (limit,)).fetchall()]
        conn.close()
        return rows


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


def approve_pro_request(req_id: int) -> Optional[str]:
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE pro_requests SET status = 'approved' WHERE id = %s RETURNING student_key;", (req_id,))
                row = cur.fetchone()
                if not row:
                    return None
                s_key = row["student_key"]
                cur.execute("UPDATE users SET is_pro = TRUE WHERE student_key = %s;", (s_key,))
                return s_key
    else:
        conn = _sqlite_conn()
        cur = conn.cursor()
        row = cur.execute("SELECT student_key FROM pro_requests WHERE id = ?", (req_id,)).fetchone()
        if not row:
            conn.close()
            return None
        s_key = row["student_key"]
        cur.execute("UPDATE pro_requests SET status = 'approved' WHERE id = ?", (req_id,))
        cur.execute("UPDATE users SET is_pro = 1 WHERE student_key = ?", (s_key,))
        conn.commit()
        conn.close()
        return s_key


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


def list_lessons(exam_level: str = "", subject: str = "", limit: int = 50) -> List[Dict[str, Any]]:
    clauses, params = [], []
    if exam_level.strip():
        clauses.append("exam_level = %s" if is_postgres() else "exam_level = ?")
        params.append(exam_level.strip())
    if subject.strip():
        clauses.append("subject = %s" if is_postgres() else "subject = ?")
        params.append(subject.strip())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(f"""
                    SELECT id, teacher_name, exam_level, subject, topic, title, description,
                           source_type, video_url, ai_summary, views, created_at, is_free, price_label, teacher_id
                    FROM lessons {where}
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
            SELECT id, teacher_name, exam_level, subject, topic, title, description,
                   source_type, video_url, ai_summary, views, created_at, is_free, price_label, teacher_id
            FROM lessons {where}
            ORDER BY id DESC LIMIT ?;
        """, tuple(params + [limit])).fetchall()]
        conn.close()
        return rows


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
    sc = (sync_code or "").strip().upper()[:20]
    sk = (student_key or "guest").strip()[:64]
    dn = (display_name or "Student").strip()[:40]
    if not sc:
        return
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO users (student_key, display_name, sync_code)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (student_key) DO UPDATE SET sync_code = EXCLUDED.sync_code, display_name = EXCLUDED.display_name;
                """, (sk, dn, sc))
    else:
        conn = _sqlite_conn()
        conn.execute("""
            INSERT INTO users (student_key, display_name, sync_code)
            VALUES (?, ?, ?)
            ON CONFLICT(student_key) DO UPDATE SET sync_code = excluded.sync_code, display_name = excluded.display_name;
        """, (sk, dn, sc))
        conn.commit()
        conn.close()


def create_teacher(name: str, email: str, password_hash: str):
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO teachers(name,email,password_hash) VALUES(%s,%s,%s) RETURNING id,name,email,workspace_name,subjects", (name[:80],email.lower()[:180],password_hash))
                return dict(cur.fetchone())
    conn=_sqlite_conn(); cur=conn.cursor()
    cur.execute("INSERT INTO teachers(name,email,password_hash) VALUES(?,?,?)", (name[:80],email.lower()[:180],password_hash))
    tid=cur.lastrowid; conn.commit(); row=dict(conn.execute("SELECT id,name,email,workspace_name,subjects FROM teachers WHERE id=?",(tid,)).fetchone()); conn.close(); return row


def get_teacher_by_email(email: str):
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM teachers WHERE email=%s",(email.lower(),)); r=cur.fetchone(); return dict(r) if r else None
    conn=_sqlite_conn(); r=conn.execute("SELECT * FROM teachers WHERE email=?",(email.lower(),)).fetchone(); conn.close(); return dict(r) if r else None


def get_teacher(teacher_id: int):
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id,name,email,workspace_name,subjects FROM teachers WHERE id=%s",(teacher_id,)); r=cur.fetchone(); return dict(r) if r else None
    conn=_sqlite_conn(); r=conn.execute("SELECT id,name,email,workspace_name,subjects FROM teachers WHERE id=?",(teacher_id,)).fetchone(); conn.close(); return dict(r) if r else None


def update_teacher(teacher_id: int, name: str, workspace_name: str, subjects: str):
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE teachers SET name=%s,workspace_name=%s,subjects=%s WHERE id=%s RETURNING id,name,email,workspace_name,subjects",(name[:80],workspace_name[:100],subjects[:1000],teacher_id)); r=cur.fetchone(); return dict(r) if r else None
    conn=_sqlite_conn(); conn.execute("UPDATE teachers SET name=?,workspace_name=?,subjects=? WHERE id=?",(name[:80],workspace_name[:100],subjects[:1000],teacher_id)); conn.commit(); r=conn.execute("SELECT id,name,email,workspace_name,subjects FROM teachers WHERE id=?",(teacher_id,)).fetchone(); conn.close(); return dict(r) if r else None


def list_teacher_lessons(teacher_id: int):
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id,teacher_name,exam_level,subject,topic,title,description,source_type,video_url,ai_summary,views,created_at,is_free,price_label FROM lessons WHERE teacher_id=%s ORDER BY id DESC",(teacher_id,))
                return [dict(r) for r in cur.fetchall()]
    conn=_sqlite_conn(); rows=[dict(r) for r in conn.execute("SELECT id,teacher_name,exam_level,subject,topic,title,description,source_type,video_url,ai_summary,views,created_at,is_free,price_label FROM lessons WHERE teacher_id=? ORDER BY id DESC",(teacher_id,)).fetchall()]; conn.close(); return rows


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
