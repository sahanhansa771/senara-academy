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
) -> int:
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO lessons (teacher_name, exam_level, subject, topic, title, description, source_type, tg_file_id, tg_message_id, video_url, ai_summary)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
                """, (teacher_name[:60], exam_level[:10], subject[:60], topic[:120], title[:140], description[:600], source_type[:20], tg_file_id[:200], tg_message_id[:60], video_url[:400], ai_summary[:1500]))
                return int(cur.fetchone()["id"])
    else:
        conn = _sqlite_conn()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO lessons (teacher_name, exam_level, subject, topic, title, description, source_type, tg_file_id, tg_message_id, video_url, ai_summary)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (teacher_name[:60], exam_level[:10], subject[:60], topic[:120], title[:140], description[:600], source_type[:20], tg_file_id[:200], tg_message_id[:60], video_url[:400], ai_summary[:1500]))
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
                           source_type, video_url, ai_summary, views, created_at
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
                   source_type, video_url, ai_summary, views, created_at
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


def log_bot_item(student_name: str, exam_level: str, subject: str, topic: str, q_type: str, question: str, answer: str) -> int:
    s_name = (student_name or "Student").strip().split()[0][:30]
    if is_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO bot_feed (student_name, exam_level, subject, topic, q_type, question, answer)
                    VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id;
                """, (s_name, exam_level[:10], subject[:50], topic[:120], q_type[:20], question[:1500], answer[:4000]))
                return int(cur.fetchone()["id"])
    else:
        conn = _sqlite_conn()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO bot_feed (student_name, exam_level, subject, topic, q_type, question, answer)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """, (s_name, exam_level[:10], subject[:50], topic[:120], q_type[:20], question[:1500], answer[:4000]))
        conn.commit()
        rid = int(cur.lastrowid)
        conn.close()
        return rid


def list_bot_feed(subject: str = "", limit: int = 40) -> List[Dict[str, Any]]:
    where = ""
    params: List[Any] = []
    if subject.strip():
        where = "WHERE subject = %s" if is_postgres() else "WHERE subject = ?"
        params.append(subject.strip())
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
