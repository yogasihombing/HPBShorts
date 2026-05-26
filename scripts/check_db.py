import os
import sqlite3

from backend.app.db.session import initialize_database_if_needed, resolve_ai_video_db_path

REQUIRED_TABLES = [
    'ai_video_jobs',
    'ai_video_usage',
    'ai_video_audit_logs',
    'ai_video_credit_wallets',
]


def check_sqlite(path: str):
    conn = sqlite3.connect(path)
    try:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        tables = {r[0] for r in rows}
    finally:
        conn.close()
    return tables


def main() -> int:
    db_url = os.environ.get('DATABASE_URL', '').strip()
    if db_url.startswith('postgresql'):
        try:
            import sqlalchemy
            from sqlalchemy import text
            eng = sqlalchemy.create_engine(db_url.replace('+asyncpg', '+psycopg2'), pool_pre_ping=True)
            with eng.connect() as conn:
                conn.execute(text('SELECT 1'))
            eng.dispose()
            print('PostgreSQL connection check: OK')
        except Exception as e:
            print(f'PostgreSQL connection check: ERROR ({e})')
            return 1
    try:
        db_path = resolve_ai_video_db_path()
        initialize_database_if_needed(db_path=db_path)
    except Exception as e:
        print(f'DB init failed: {e}')
        return 1

    if not db_url or db_url.startswith('sqlite'):
        path = db_path
        tables = check_sqlite(path)
    else:
        # Current app data layer keeps AI Video persistence in sqlite file.
        # PostgreSQL connectivity should be verified via /api/health/ready.
        path = db_path
        tables = check_sqlite(path)

    missing = [t for t in REQUIRED_TABLES if t not in tables]
    if missing:
        print('DB CHECK ERROR. Missing tables:', ', '.join(missing))
        return 1

    print('DB CHECK OK')
    print('Tables:', ', '.join(sorted(REQUIRED_TABLES)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
