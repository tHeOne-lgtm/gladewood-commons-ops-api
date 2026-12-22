"""Turn on row level security for every table in the public schema (2026-12-22).

Why: the Supabase linter (rule 0013, rls_disabled_in_public) flagged all 34
public tables. The project's publishable key ships in the staff app, portal
and Command Center bundles, and with RLS off that key can read and write
these tables through Supabase's REST endpoint (/rest/v1).

Nothing in the front ends reads tables through Supabase: they use it only
for sign-in, and every data call goes through this API. The API connects
with DATABASE_URL as the role that ran these migrations, which owns the
tables, so it is not subject to RLS. Enabling RLS with no policies therefore
denies the anon and authenticated roles and leaves the API unchanged.

The grants to anon and authenticated are also revoked, and the default
grants for tables this role creates later are revoked too, so a future table
is closed even before its RLS is turned on. Those roles exist only on
Supabase; the block skips them on a plain Postgres (CI, local tests).

CI fails if any public table has RLS off after migrations, so every new
migration must enable it on the tables it creates.

Revision ID: 0014
Revises: 0013
"""
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        DECLARE t record;
        BEGIN
          FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
            EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.tablename);
          END LOOP;

          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon')
             AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
            REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
            REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated;
            ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated;
            ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM anon, authenticated;
          END IF;
        END $$;
        """
    )


def downgrade() -> None:
    # Turns RLS back off. The revoked grants are not restored: putting them
    # back would reopen the tables to the publishable key.
    op.execute(
        """
        DO $$
        DECLARE t record;
        BEGIN
          FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
            EXECUTE format('ALTER TABLE public.%I DISABLE ROW LEVEL SECURITY', t.tablename);
          END LOOP;
        END $$;
        """
    )
