from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('railway', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='add_train',
            name='total_seats',
            field=models.PositiveIntegerField(default=72),
        ),
    ]
