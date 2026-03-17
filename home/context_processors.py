from .mixins import (
    ACADEMIC_MANAGE_ROLES,
    ACADEMIC_VIEW_ROLES,
    APPROVAL_ROLES,
    BILLING_ACCESS_ROLES,
    BILLING_MANAGE_ROLES,
    NOTIFICATION_ACCESS_ROLES,
    NOTIFICATION_TEMPLATE_ROLES,
    REPORT_ACCESS_ROLES,
    STUDENT_MANAGE_ROLES,
    STUDENT_VIEW_ROLES,
    USER_ADMIN_ROLES,
    get_user_role_names,
    user_has_any_role,
    user_has_legacy_full_access,
)


def navigation_permissions(request):
    user = getattr(request, "user", None)

    if not user or not user.is_authenticated:
        return {
            "user_role_names": [],
            "is_admin": False,
            "is_principal": False,
            "is_accountant": False,
            "is_cashier": False,
            "legacy_full_access": False,
            "can_manage_users": False,
            "can_access_students": False,
            "can_manage_students": False,
            "can_access_academics": False,
            "can_manage_academics": False,
            "can_access_billing": False,
            "can_manage_billing": False,
            "can_access_approvals": False,
            "can_access_notifications": False,
            "can_manage_notification_templates": False,
            "can_access_reports": False,
        }

    legacy_full_access = user_has_legacy_full_access(user)

    def allow(*roles):
        return legacy_full_access or user_has_any_role(user, *roles)

    return {
        "user_role_names": get_user_role_names(user),
        "is_admin": user_has_any_role(user, "ADMIN"),
        "is_principal": user_has_any_role(user, "PRINCIPAL"),
        "is_accountant": user_has_any_role(user, "ACCOUNTANT"),
        "is_cashier": user_has_any_role(user, "CASHIER"),
        "legacy_full_access": legacy_full_access,
        "can_manage_users": allow(*USER_ADMIN_ROLES),
        "can_access_students": allow(*STUDENT_VIEW_ROLES),
        "can_manage_students": allow(*STUDENT_MANAGE_ROLES),
        "can_access_academics": allow(*ACADEMIC_VIEW_ROLES),
        "can_manage_academics": allow(*ACADEMIC_MANAGE_ROLES),
        "can_access_billing": allow(*BILLING_ACCESS_ROLES),
        "can_manage_billing": allow(*BILLING_MANAGE_ROLES),
        "can_access_approvals": allow(*APPROVAL_ROLES),
        "can_access_notifications": allow(*NOTIFICATION_ACCESS_ROLES),
        "can_manage_notification_templates": allow(*NOTIFICATION_TEMPLATE_ROLES),
        "can_access_reports": allow(*REPORT_ACCESS_ROLES),
    }
