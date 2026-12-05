from django.db import migrations
from django.db.models.functions import Lower, Trim


def label_wedding_day(apps, schema_editor):
    WeddingEvent = apps.get_model('planner', 'WeddingEvent')
    WeddingEvent.objects.using(schema_editor.connection.alias).filter(
        is_wedding_day=True,
    ).alias(normalized_name=Lower(Trim('name'))).filter(
        normalized_name='wedding day',
    ).update(name='Wedding Day (Anand Karaj)')


class Migration(migrations.Migration):
    dependencies = [('planner', '0025_normalize_reception_names')]
    operations = [migrations.RunPython(label_wedding_day, migrations.RunPython.noop)]
