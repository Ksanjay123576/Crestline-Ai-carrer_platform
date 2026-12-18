from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('assessments', '0006_question_difficulty'),
    ]

    operations = [
        migrations.AddField(
            model_name='assessmentattempt',
            name='difficulty',
            field=models.CharField(
                choices=[
                    ('easy', 'Easy'),
                    ('medium', 'Medium'),
                    ('hard', 'Hard'),
                ],
                blank=True,
                default='',
                max_length=10,
            ),
        ),
    ]
