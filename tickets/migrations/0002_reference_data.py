from django.db import migrations


def seed_reference_data(apps, schema_editor):
    Category = apps.get_model("tickets", "Category")
    Group = apps.get_model("auth", "Group")
    db = schema_editor.connection.alias
    for name in ["Желі", "Жабдық", "Бағдарламалық жасақтама", "Есептік жазба", "Басқа"]:
        Category.objects.using(db).get_or_create(name=name)
    for name in ["Қызметкер", "IT маманы"]:
        Group.objects.using(db).get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("tickets", "0001_initial"), ("auth", "0012_alter_user_first_name_max_length")]
    operations = [migrations.RunPython(seed_reference_data, migrations.RunPython.noop)]