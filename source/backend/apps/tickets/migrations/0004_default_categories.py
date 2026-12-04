"""Data migration (week 5): make sure the default categories exist.

Uses apps.get_model() — the historical model — never a direct import, so this
migration keeps working after the Category model changes in the future.
"""

from django.db import migrations

DEFAULT_CATEGORIES = ["Phần cứng", "Phần mềm", "Mạng", "Tài khoản"]


def create_default_categories(apps, schema_editor):
    Category = apps.get_model("tickets", "Category")
    for name in DEFAULT_CATEGORIES:
        Category.objects.get_or_create(name=name)


def remove_unused_default_categories(apps, schema_editor):
    # Reverse: only delete defaults that no ticket uses (category is PROTECT).
    Category = apps.get_model("tickets", "Category")
    Category.objects.filter(name__in=DEFAULT_CATEGORIES, tickets__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("tickets", "0003_week05_indexes_constraints")]

    operations = [
        migrations.RunPython(create_default_categories, remove_unused_default_categories),
    ]
