from django.views.generic import TemplateView


class HomeView(TemplateView):
    """Home dashboard view."""

    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated:
            context["user_groups"] = self.request.user.groups.all()
        return context
