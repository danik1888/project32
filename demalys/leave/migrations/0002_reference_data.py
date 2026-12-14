from django.db import migrations


def seed_reference_data(apps, schema_editor):
    LeaveType = apps.get_model("leave", "LeaveType")
    Group = apps.get_model("auth", "Group")
    db = schema_editor.connection.alias
    for name in ["Жыл сайынғы демалыс", "Қосымша демалыс"]:
        LeaveType.objects.using(db).get_or_create(name=name)
    for name in ["Қызметкер", "Басшы"]:
        Group.objects.using(db).get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("leave", "0001_initial"), ("auth", "0012_alter_user_first_name_max_length")]
    operations = [migrations.RunPython(seed_reference_data, migrations.RunPython.noop)]