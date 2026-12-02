"""Moves every existing table in Supabase's public schema into a 'backup_sept'
schema (nothing is deleted), so the new AquaFill tables can be created fresh.
Runs only once: if backup_sept already exists, it does nothing."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'aquafill_project'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'aquafill_project.settings')

import django  # noqa: E402
django.setup()
from django.db import connection, transaction  # noqa: E402

if connection.vendor != 'postgresql':
    sys.exit('Not connected to PostgreSQL/Supabase - check DATABASE_URL in .env. Nothing was changed.')

with connection.cursor() as c:
    c.execute("SELECT 1 FROM information_schema.schemata WHERE schema_name = 'backup_sept'")
    if c.fetchone():
        print('backup_sept already exists - old tables were backed up before. Skipping.')
        sys.exit(0)
    c.execute("SELECT table_name FROM information_schema.tables "
              "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY table_name")
    tables = [r[0] for r in c.fetchall()]

print('Tables found in public:', tables or 'none')
with transaction.atomic(), connection.cursor() as c:
    c.execute('CREATE SCHEMA backup_sept')
    for t in tables:
        c.execute(f'SELECT count(*) FROM public."{t}"')
        rows = c.fetchone()[0]
        c.execute(f'ALTER TABLE public."{t}" SET SCHEMA backup_sept')
        print(f'  moved {t} ({rows} rows) -> backup_sept.{t}')
print('Backup done. Old data is kept in the backup_sept schema.')
