from app.modules.audit.models import AuditLog


def audit(db, actor, action, resource=None, details=None):
    db.add(
        AuditLog(
            actor_id=actor, action=action, resource_id=resource, details=details or {}
        )
    )
