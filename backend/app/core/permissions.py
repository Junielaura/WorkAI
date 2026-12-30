from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    COLLABORATOR = "collaborator"
    VALIDATOR = "validator"
    READER = "reader"


class Permission(StrEnum):
    ORG_READ = "org:read"
    ORG_MANAGE = "org:manage"
    MEMBER_READ = "member:read"
    MEMBER_MANAGE = "member:manage"
    DOCUMENT_READ = "document:read"
    DOCUMENT_WRITE = "document:write"
    REPORT_READ = "report:read"
    REPORT_WRITE = "report:write"
    REPORT_VALIDATE = "report:validate"
    DASHBOARD_READ = "dashboard:read"
    DASHBOARD_WRITE = "dashboard:write"
    TASK_READ = "task:read"
    TASK_WRITE = "task:write"
    WORKFLOW_READ = "workflow:read"
    WORKFLOW_WRITE = "workflow:write"
    WORKFLOW_RUN = "workflow:run"
    BILLING_READ = "billing:read"
    BILLING_MANAGE = "billing:manage"
    ADMIN_ACCESS = "admin:access"
    FORECAST_READ = "forecast:read"
    FORECAST_WRITE = "forecast:write"


_ALL: set[Permission] = set(Permission)

ROLE_PERMISSIONS: dict[Role, set[Permission]] = {
    Role.OWNER: set(_ALL),
    Role.ADMIN: {
        Permission.ORG_READ,
        Permission.ORG_MANAGE,
        Permission.MEMBER_READ,
        Permission.MEMBER_MANAGE,
        Permission.DOCUMENT_READ,
        Permission.DOCUMENT_WRITE,
        Permission.REPORT_READ,
        Permission.REPORT_WRITE,
        Permission.REPORT_VALIDATE,
        Permission.DASHBOARD_READ,
        Permission.DASHBOARD_WRITE,
        Permission.TASK_READ,
        Permission.TASK_WRITE,
        Permission.WORKFLOW_READ,
        Permission.WORKFLOW_WRITE,
        Permission.WORKFLOW_RUN,
        Permission.BILLING_READ,
        Permission.BILLING_MANAGE,
        Permission.ADMIN_ACCESS,
        Permission.FORECAST_READ,
        Permission.FORECAST_WRITE,
    },
    Role.COLLABORATOR: {
        Permission.ORG_READ,
        Permission.MEMBER_READ,
        Permission.DOCUMENT_READ,
        Permission.DOCUMENT_WRITE,
        Permission.REPORT_READ,
        Permission.REPORT_WRITE,
        Permission.DASHBOARD_READ,
        Permission.DASHBOARD_WRITE,
        Permission.TASK_READ,
        Permission.TASK_WRITE,
        Permission.WORKFLOW_READ,
        Permission.WORKFLOW_WRITE,
        Permission.WORKFLOW_RUN,
    },
    Role.VALIDATOR: {
        Permission.ORG_READ,
        Permission.DOCUMENT_READ,
        Permission.REPORT_READ,
        Permission.REPORT_VALIDATE,
        Permission.DASHBOARD_READ,
        Permission.TASK_READ,
        Permission.WORKFLOW_READ,
    },
    Role.READER: {
        Permission.ORG_READ,
        Permission.DOCUMENT_READ,
        Permission.REPORT_READ,
        Permission.DASHBOARD_READ,
        Permission.TASK_READ,
        Permission.WORKFLOW_READ,
    },
}


def role_has_permission(role: str | Role, permission: Permission) -> bool:
    try:
        parsed = Role(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(parsed, set())
