from django.db import migrations


def order_renamed_templates(apps, schema_editor):
    templates = apps.get_model('planner', 'EventTemplate').objects.using(schema_editor.connection.alias)
    for name, reference in [
        ('1. Roka / Thaka', 1),
        ('2. Chunni (For the Girl)', 2),
        ('Kurmai (For the Boy)', 3),
    ]:
        templates.filter(name__iexact=name, order_reference__isnull=True).update(order_reference=reference)


class Migration(migrations.Migration):
    dependencies = [('planner', '0027_alter_eventtemplate_options_and_more')]
    operations = [migrations.RunPython(order_renamed_templates, migrations.RunPython.noop)]
