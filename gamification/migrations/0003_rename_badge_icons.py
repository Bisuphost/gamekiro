from django.db import migrations

ICON_RENAMES = {
    "🌟": "star",
    "📝": "pencil-square",
    "🎉": "rocket-launch",
}


def rename_icons(apps, schema_editor):
    Badge = apps.get_model("gamification", "Badge")
    for old_icon, new_icon in ICON_RENAMES.items():
        Badge.objects.filter(icon=old_icon).update(icon=new_icon)


def revert_icons(apps, schema_editor):
    Badge = apps.get_model("gamification", "Badge")
    for old_icon, new_icon in ICON_RENAMES.items():
        Badge.objects.filter(icon=new_icon).update(icon=old_icon)


class Migration(migrations.Migration):
    dependencies = [
        ("gamification", "0002_seed_badges"),
    ]

    operations = [
        migrations.RunPython(rename_icons, revert_icons),
    ]
