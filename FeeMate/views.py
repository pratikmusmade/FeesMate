from django.views.generic import TemplateView

from home.mixins import (
    ROLE_ACCOUNTANT,
    ROLE_ADMIN,
    ROLE_CASHIER,
    ROLE_PRINCIPAL,
    ROLE_STUDENT,
    user_has_any_role,
)


class HomeView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        if user.is_authenticated:
            context["user_groups"] = user.groups.all()

            context["is_admin"] = user_has_any_role(user, ROLE_ADMIN)
            context["is_principal"] = user_has_any_role(user, ROLE_PRINCIPAL)
            context["is_accountant"] = user_has_any_role(user, ROLE_ACCOUNTANT)
            context["is_cashier"] = user_has_any_role(user, ROLE_CASHIER)
            context["is_student"] = user_has_any_role(user, ROLE_STUDENT)

            context["can_access_students"] = user_has_any_role(
                user, ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT
            )
            context["can_access_academics"] = user_has_any_role(
                user, ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT
            )
            context["can_access_billing"] = user_has_any_role(
                user, ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT, ROLE_CASHIER
            )
            context["can_access_reports"] = user_has_any_role(
                user, ROLE_ADMIN, ROLE_PRINCIPAL, ROLE_ACCOUNTANT
            )
            context["can_access_users"] = user_has_any_role(user, ROLE_ADMIN)
        else:
            context["user_groups"] = []
            context["is_admin"] = False
            context["is_principal"] = False
            context["is_accountant"] = False
            context["is_cashier"] = False
            context["is_student"] = False
            context["can_access_students"] = False
            context["can_access_academics"] = False
            context["can_access_billing"] = False
            context["can_access_reports"] = False
            context["can_access_users"] = False

        return context