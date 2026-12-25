from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('auctions', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='auction',
            name='is_demo',
            field=models.BooleanField(default=False, verbose_name='demo'),
        ),
    ]
