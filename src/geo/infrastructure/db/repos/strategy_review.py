"""Transactional, tenant-scoped review queue. Workers supply trusted clock and scope."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection


def scan(db: Connection, tenant: UUID, platform: str, model: str, now: datetime) -> int:
    result = db.execute(
        text("""
        WITH latest AS (
          SELECT DISTINCT ON (p.strategy_id,p.strategy_version) p.*
          FROM geo_core.strategy_use_policies p
          WHERE p.tenant_id=:tenant AND p.platform_id=:platform AND p.recorded_at<=:now
          ORDER BY p.strategy_id,p.strategy_version,p.policy_version DESC
        )
        INSERT INTO geo_core.strategy_review_jobs(
          tenant_id,strategy_id,strategy_version,platform_id,policy_version,model_version,reason,available_at
        )
        SELECT p.tenant_id,p.strategy_id,p.strategy_version,p.platform_id,p.policy_version,
          :model,checks.reason,:now
        FROM latest p JOIN geo_core.geo_strategies s USING(strategy_id,strategy_version)
        CROSS JOIN LATERAL (VALUES
          ('EXPIRED_AUTHORIZATION',p.valid_until<=:now),
          ('REVIEW_DUE',p.review_required OR p.next_review_at<=:now),
          ('PLATFORM_MODEL_CHANGED',cardinality(p.model_version_scope)>0 AND NOT (:model=ANY(p.model_version_scope))),
          ('STALE_EVIDENCE',p.last_verified_at+make_interval(secs=>p.evidence_window_seconds)<=:now),
          ('EMERGENCY_SUSPENSION',p.suspension_reason='EMERGENCY_SUSPENSION')
        ) checks(reason, due)
        WHERE checks.due AND s.lifecycle_status<>'S12_RETIRED_NEGATIVE'
        ON CONFLICT DO NOTHING
    """),
        {"tenant": tenant, "platform": platform, "model": model, "now": now},
    )
    return result.rowcount


def claim(db: Connection, tenant: UUID, platform: str, now: datetime) -> dict | None:
    scope = {"tenant": tenant, "platform": platform, "now": now}
    db.execute(
        text("""
        UPDATE geo_core.strategy_review_jobs SET
          status=CASE WHEN attempt=5 THEN 'FAILED' ELSE 'PENDING' END,
          available_at=:now+make_interval(secs=>least(3600,30*(1<<attempt))),
          lease_until=NULL,
          history=history||jsonb_build_array(jsonb_build_object('event','TIMEOUT','at',CAST(:now AS timestamptz),'attempt',attempt))
        WHERE tenant_id=:tenant AND platform_id=:platform AND status='RUNNING' AND lease_until<=:now
    """),
        scope,
    )
    item = (
        db.execute(
            text("""
        WITH next AS (
          SELECT job_id FROM geo_core.strategy_review_jobs
          WHERE tenant_id=:tenant AND platform_id=:platform AND status='PENDING'
            AND available_at<=:now AND attempt<5
          ORDER BY available_at,job_id LIMIT 1 FOR UPDATE SKIP LOCKED
        )
        UPDATE geo_core.strategy_review_jobs j SET status='RUNNING',attempt=j.attempt+1,
          lease_until=:now+interval '5 minutes',
          history=j.history||jsonb_build_array(jsonb_build_object('event','CLAIM','at',CAST(:now AS timestamptz),'attempt',j.attempt+1))
        FROM next WHERE j.job_id=next.job_id RETURNING j.*
    """),
            scope,
        )
        .mappings()
        .one_or_none()
    )
    return dict(item) if item else None


def complete(
    db: Connection,
    tenant: UUID,
    platform: str,
    job: UUID,
    attempt: int,
    now: datetime,
    evidence_ref: str,
) -> bool:
    if not evidence_ref.strip() or len(evidence_ref) > 300:
        raise ValueError("An opaque review evidence reference is required.")
    result = db.execute(
        text("""
        UPDATE geo_core.strategy_review_jobs SET status='DONE',lease_until=NULL,evidence_ref=:ref,
          history=history||jsonb_build_array(jsonb_build_object('event','COMPLETE','at',CAST(:now AS timestamptz),'attempt',attempt))
        WHERE tenant_id=:tenant AND platform_id=:platform AND job_id=:job
          AND status='RUNNING' AND attempt=:attempt AND lease_until>:now
    """),
        {
            "tenant": tenant,
            "platform": platform,
            "job": job,
            "attempt": attempt,
            "now": now,
            "ref": evidence_ref,
        },
    )
    return result.rowcount == 1


REVIEW_EVENTS = frozenset(
    {
        "PLATFORM_VERSION_CHANGED",
        "EVIDENCE_REVOKED",
        "CONSENT_REVOKED",
        "STRATEGY_CONFIG_CHANGED",
        "FACT_EXPIRED",
        "EMERGENCY_SUSPENSION",
        "ABNORMAL_COST",
        "EFFECT_DECAY",
    }
)


def signal_review(
    db: Connection,
    tenant: UUID,
    platform: str,
    strategy: str,
    version: str,
    event: str,
    observed_version: str,
    now: datetime,
) -> bool:
    """Trusted notice only. The operation cannot mutate a lifecycle or policy."""
    if (
        event not in REVIEW_EVENTS
        or now.utcoffset() is None
        or not observed_version.strip()
    ):
        raise ValueError("Invalid lifecycle review event.")
    return (
        db.execute(
            text("""
        INSERT INTO geo_core.strategy_review_jobs(
          tenant_id,strategy_id,strategy_version,platform_id,policy_version,model_version,reason,available_at
        )
        SELECT p.tenant_id,p.strategy_id,p.strategy_version,p.platform_id,p.policy_version,
               :observed_version,:event,:now
        FROM geo_core.strategy_use_policies p JOIN geo_core.geo_strategies s USING(strategy_id,strategy_version)
        WHERE p.tenant_id=:tenant AND p.platform_id=:platform AND p.strategy_id=:strategy
          AND p.strategy_version=:version AND p.recorded_at<=:now
          AND s.lifecycle_status<>'S12_RETIRED_NEGATIVE'
        ORDER BY p.policy_version DESC LIMIT 1
        ON CONFLICT DO NOTHING
    """),
            {
                "tenant": tenant,
                "platform": platform,
                "strategy": strategy,
                "version": version,
                "event": event,
                "observed_version": observed_version,
                "now": now,
            },
        ).rowcount
        == 1
    )


def retry(
    db: Connection, tenant: UUID, platform: str, job: UUID, attempt: int, now: datetime
) -> bool:
    """Only the current live claimant can report a retryable failure."""
    return (
        db.execute(
            text("""
        UPDATE geo_core.strategy_review_jobs SET
          status=CASE WHEN attempt=5 THEN 'FAILED' ELSE 'PENDING' END,
          available_at=:now+make_interval(secs=>least(3600,30*(1<<attempt))),
          lease_until=NULL,
          history=history||jsonb_build_array(jsonb_build_object('event','RETRY','at',CAST(:now AS timestamptz),'attempt',attempt))
        WHERE tenant_id=:tenant AND platform_id=:platform AND job_id=:job
          AND status='RUNNING' AND attempt=:attempt AND lease_until>:now
    """),
            {
                "tenant": tenant,
                "platform": platform,
                "job": job,
                "attempt": attempt,
                "now": now,
            },
        ).rowcount
        == 1
    )
