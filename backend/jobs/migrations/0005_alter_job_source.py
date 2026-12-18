from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('jobs', '0004_job_salary_estimate_source_site'),
    ]

    operations = [
        migrations.AlterField(
            model_name='job',
            name='source',
            field=models.CharField(
                choices=[
                    ('adzuna', 'Adzuna'),
                    ('jooble', 'Jooble'),
                    ('jobicy', 'Jobicy'),
                ],
                max_length=20,
            ),
        ),
    ]
