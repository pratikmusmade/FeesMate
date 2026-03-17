from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand


GROUP_CONFIG = {
    "ADMIN": {
        "actions": ["add", "change", "delete", "view"],
        "models": "__all__",
    },
    "PRINCIPAL": {
        "actions": ["view", "change"],
        "models": [
            "student",
            "course",
            "enrollment",
            "invoice",
            "payment",
            "feeitem",
            "discount",
            "invoicediscount",
            "invoiceline",
            "paymentapprovalrequest",
            "approvalaction",
            "notificationtemplate",
            "notificationlog",
        ],
    },
    "ACCOUNTANT": {
        "actions": ["view", "add", "change"],
        "models": [
            "student",
            "course",
            "enrollment",
            "invoice",
            "payment",
            "feeitem",
            "discount",
            "invoicediscount",
            "invoiceline",
            "paymentapprovalrequest",
            "notificationtemplate",
            "notificationlog",
        ],
    },
    "CASHIER": {
        "actions": ["view", "add", "change"],
        "models": [
            "invoice",
            "payment",
            "paymentapprovalrequest",
            "notificationlog",
        ],
    },
    "STUDENT": {
        "actions": ["view"],
        "models": ["student", "invoice", "payment", "notificationlog"],
    },
}


class Command(BaseCommand):
    help = "Create FeeMate groups and assign model permissions"

    def handle(self, *args, **kwargs):
        models = apps.get_models()

        for group_name, config in GROUP_CONFIG.items():
            group, _ = Group.objects.get_or_create(name=group_name)
            permissions = []

            for model in models:
                model_name = model._meta.model_name

                if config["models"] != "__all__" and model_name not in config["models"]:
                    continue

                content_type = ContentType.objects.get_for_model(model)
                for action in config["actions"]:
                    codename = f"{action}_{model_name}"
                    try:
                        permissions.append(
                            Permission.objects.get(codename=codename, content_type=content_type)
                        )
                    except Permission.DoesNotExist:
                        continue

            group.permissions.set(permissions)
            self.stdout.write(
                self.style.SUCCESS(f"{group_name} ready with {len(permissions)} permissions")
            )
