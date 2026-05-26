import os
import sys

from backend.app.db.session import initialize_database_if_needed, resolve_ai_video_db_path


def main() -> int:
    db_url = os.environ.get('DATABASE_URL', '').strip()
    print(f'Initializing database. DATABASE_URL={db_url or "(sqlite default)"}')
    if db_url.startswith('postgresql'):
      print('INFO: PostgreSQL URL terdeteksi. Saat ini tabel AI Video utama tetap di SQLite internal untuk kompatibilitas kode existing.')
    try:
      db_path = resolve_ai_video_db_path()
      initialize_database_if_needed(db_path=db_path)
      print(f'AI Video tables initialized/verified (idempotent). path={db_path}')
      return 0
    except Exception as e:
      print(f'ERROR init_db: {e}')
      return 1


if __name__ == '__main__':
    raise SystemExit(main())
