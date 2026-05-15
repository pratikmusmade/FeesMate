from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseForbidden


ROLE_ADMIN = "ADMIN"
ROLE_PRINCIPAL = "PRINCIPAL"
ROLE_ACCOUNTANT = "ACCOUNTANT"
ROLE_CASHIER = "CASHIER"
ROLE_STUDENT = "STUDENT"

FEE_MATE_ROLES = [
    ROLE_ADMIN,
    ROLE_PRINCIPAL,
    ROLE_ACCOUNTANT,
    ROLE_CASHIER,
    ROLE_STUDENT,
]

STUDENT_VIEW_ROLES = [ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT]
STUDENT_MANAGE_ROLES = [ROLE_ADMIN, ROLE_PRINCIPAL]
ACADEMIC_VIEW_ROLES = [ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT]
ACADEMIC_MANAGE_ROLES = [ROLE_ADMIN, ROLE_PRINCIPAL]
BILLING_ACCESS_ROLES = [ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT, ROLE_CASHIER]
BILLING_MANAGE_ROLES = [ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT]
APPROVAL_ROLES = [ROLE_ADMIN, ROLE_PRINCIPAL]
NOTIFICATION_ACCESS_ROLES = [ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT, ROLE_CASHIER]
NOTIFICATION_TEMPLATE_ROLES = [ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT]
REPORT_ACCESS_ROLES = [ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT]
USER_ADMIN_ROLES = [ROLE_ADMIN]


def get_user_role_names(user):
    if not getattr(user, "is_authenticated", False):
        return []
    return list(user.groups.values_list("name", flat=True))


def user_has_any_role(user, *roles):
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name__in=roles).exists()


def user_has_feemate_role(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name__in=FEE_MATE_ROLES).exists()


def user_has_legacy_full_access(user):
    return getattr(user, "is_authenticated", False) and not user.is_superuser and not user_has_feemate_role(user)


class GroupRequiredMixin(LoginRequiredMixin):
    """
    Mixin to require user to be a member of specific groups.
    """

    required_groups = None
    require_all_groups = None
    permission_denied_message = "You do not have permission to access this page."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        if not self.check_group_permission(request.user):
            messages.error(request, self.get_permission_denied_message())
            return HttpResponseForbidden("Insufficient permissions")

        return super().dispatch(request, *args, **kwargs)

    def check_group_permission(self, user):
        if user.is_superuser or user_has_legacy_full_access(user):
            return True

        user_groups = user.groups.values_list("name", flat=True)

        if self.require_all_groups:
            return all(group in user_groups for group in self.require_all_groups)

        if self.required_groups:
            return any(group in user_groups for group in self.required_groups)

        return True

    def get_required_groups_display(self):
        if self.require_all_groups:
            return " AND ".join(self.require_all_groups)
        if self.required_groups:
            return " OR ".join(self.required_groups)
        return "Login required"

    def get_permission_denied_message(self):
        return f"Access denied. Required role: {self.get_required_groups_display()}"


class AdminRequiredMixin(GroupRequiredMixin):
    required_groups = USER_ADMIN_ROLES


class PrincipalOrAdminMixin(GroupRequiredMixin):
    required_groups = APPROVAL_ROLES


class AccountantMixin(GroupRequiredMixin):
    required_groups = BILLING_MANAGE_ROLES


class CashierMixin(GroupRequiredMixin):
    required_groups = BILLING_ACCESS_ROLES


class StudentViewMixin(GroupRequiredMixin):
    required_groups = STUDENT_VIEW_ROLES


class StudentManageMixin(GroupRequiredMixin):
    required_groups = STUDENT_MANAGE_ROLES


class AcademicViewMixin(GroupRequiredMixin):
    required_groups = ACADEMIC_VIEW_ROLES


class AcademicManageMixin(GroupRequiredMixin):
    required_groups = ACADEMIC_MANAGE_ROLES


class BillingAccessMixin(GroupRequiredMixin):
    required_groups = BILLING_ACCESS_ROLES


class BillingManageMixin(GroupRequiredMixin):
    required_groups = BILLING_MANAGE_ROLES


class ApprovalRequiredMixin(GroupRequiredMixin):
    required_groups = APPROVAL_ROLES


class NotificationAccessMixin(GroupRequiredMixin):
    required_groups = NOTIFICATION_ACCESS_ROLES


class NotificationTemplateManageMixin(GroupRequiredMixin):
    required_groups = NOTIFICATION_TEMPLATE_ROLES


class ReportsAccessMixin(GroupRequiredMixin):
    required_groups = REPORT_ACCESS_ROLES


class UserAdministrationMixin(GroupRequiredMixin):
    required_groups = USER_ADMIN_ROLES

class StudentOnlyMixin(GroupRequiredMixin):
    required_groups = [ROLE_STUDENT]

def group_required(groups=None, require_all=False):
    """Decorator for function-based views to require group membership."""

    groups = groups or []

    def decorator(view_func):
        @login_required
        def _wrapped_view(request, *args, **kwargs):
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            user_groups = request.user.groups.values_list("name", flat=True)
            has_permission = (
                all(group in user_groups for group in groups)
                if require_all
                else any(group in user_groups for group in groups)
            )

            if not has_permission:
                role_label = " AND ".join(groups) if require_all else " OR ".join(groups)
                messages.error(request, f"Access denied. Required role: {role_label}")
                return HttpResponseForbidden("Insufficient permissions")

            return view_func(request, *args, **kwargs)

        return _wrapped_view

    return decorator


admin_required = lambda f: group_required(USER_ADMIN_ROLES)(f)
principal_or_admin_required = lambda f: group_required(APPROVAL_ROLES)(f)
accountant_required = lambda f: group_required(BILLING_MANAGE_ROLES)(f)
cashier_required = lambda f: group_required(BILLING_ACCESS_ROLES)(f)

def can_access_students(user):
    return user_has_any_role(user, *STUDENT_VIEW_ROLES)


def can_manage_students(user):
    return user_has_any_role(user, *STUDENT_MANAGE_ROLES)


def can_access_academics(user):
    return user_has_any_role(user, *ACADEMIC_VIEW_ROLES)


def can_manage_academics(user):
    return user_has_any_role(user, *ACADEMIC_MANAGE_ROLES)


def can_access_billing(user):
    return user_has_any_role(user, *BILLING_ACCESS_ROLES)


def can_manage_billing(user):
    return user_has_any_role(user, *BILLING_MANAGE_ROLES)


def can_access_reports(user):
    return user_has_any_role(user, *REPORT_ACCESS_ROLES)


def can_access_notifications(user):
    return user_has_any_role(user, *NOTIFICATION_ACCESS_ROLES)


def can_manage_notification_templates(user):
    return user_has_any_role(user, *NOTIFICATION_TEMPLATE_ROLES)


def can_access_user_admin(user):
    return user_has_any_role(user, *USER_ADMIN_ROLES)


def can_access_approvals(user):
    return user_has_any_role(user, *APPROVAL_ROLES)


def is_student_user(user):
    return user_has_any_role(user, ROLE_STUDENT)


def is_admin_user(user):
    return user_has_any_role(user, ROLE_ADMIN)


def is_principal_user(user):
    return user_has_any_role(user, ROLE_PRINCIPAL)


def is_accountant_user(user):
    return user_has_any_role(user, ROLE_ACCOUNTANT)


def is_cashier_user(user):
    return user_has_any_role(user, ROLE_CASHIER)

