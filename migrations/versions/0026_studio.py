"""Isolated, versioned local workbench and fenced task queue."""

from alembic import op

revision = "0026_studio"
down_revision = "0025_pilot002_query"


def upgrade():
    op.execute("""
    CREATE SCHEMA geo_studio;
    REVOKE ALL ON SCHEMA geo_studio FROM PUBLIC;
    CREATE TABLE geo_studio.records(
        space text NOT NULL, kind text NOT NULL, name text NOT NULL,
        revision int NOT NULL CHECK(revision>0), body jsonb NOT NULL,
        created timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(space,kind,name,revision));
    CREATE TABLE geo_studio.jobs(
        id uuid PRIMARY KEY, space text NOT NULL, kind text NOT NULL,
        dedup text NOT NULL, payload jsonb NOT NULL, priority int NOT NULL,
        status text NOT NULL DEFAULT 'queued' CHECK(status IN
        ('queued','running','failed','paused','cancelled','done')),
        attempt int NOT NULL DEFAULT 0, owner uuid, lease timestamptz,
        checkpoint jsonb, result jsonb, error text,
        created timestamptz NOT NULL DEFAULT clock_timestamp(),
        updated timestamptz NOT NULL DEFAULT clock_timestamp(),
        UNIQUE(space,dedup));
    CREATE INDEX dispatch ON geo_studio.jobs(status,priority DESC,created);
    CREATE TABLE geo_studio.events(
        seq bigserial PRIMARY KEY, job uuid REFERENCES geo_studio.jobs(id),
        status text NOT NULL, attempt int NOT NULL,
        ts timestamptz NOT NULL DEFAULT clock_timestamp());
    CREATE FUNCTION geo_studio.track() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN

      IF TG_OP='INSERT' OR (NEW.status,NEW.attempt) IS DISTINCT FROM (OLD.status,OLD.attempt) THEN
        INSERT INTO geo_studio.events(job,status,attempt) VALUES(NEW.id,NEW.status,NEW.attempt);
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER task_trace AFTER INSERT OR UPDATE ON geo_studio.jobs
      FOR EACH ROW EXECUTE FUNCTION geo_studio.track();
    """)


def downgrade():
    op.execute("""
    DROP TABLE geo_studio.events,geo_studio.jobs,geo_studio.records;
    DROP FUNCTION geo_studio.track();
    DROP SCHEMA geo_studio RESTRICT;
    """)
