import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def drop_leftover_tables(apps, schema_editor):
    """
    Remove tables left behind by a failed run of SimpleJWT's original
    0001 migration (TiDB/MySQL DDL is not rolled back with the migration).

    The original migration creates these tables and then fails when it tries
    to add the unique token OneToOneField with ALTER TABLE. Because the
    migration was not recorded, the next deploy retries it and would hit
    "table already exists" unless the partial tables are removed first.
    """
    tables = schema_editor.connection.introspection.table_names()
    with schema_editor.connection.cursor() as cursor:
        for table in (
            "token_blacklist_blacklistedtoken",
            "token_blacklist_outstandingtoken",
        ):
            if table in tables:
                cursor.execute(
                    f"DROP TABLE {schema_editor.quote_name(table)}"
                )


class Migration(migrations.Migration):
    """
    TiDB-compatible replacement for SimpleJWT's token_blacklist migrations.

    The upstream chain starts with AutoField ids and then changes them to
    BigAutoField, and adds the BlacklistedToken.token OneToOneField with a
    separate ALTER TABLE. TiDB rejects both (error 8200: adding a UNIQUE
    column via ALTER TABLE, and modifying an AUTO_INCREMENT column).

    We create the final schema directly in one CREATE TABLE pass. The later
    migration names are kept as state no-ops so existing databases (which
    already applied them) stay in sync and fresh databases work on TiDB.
    """

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(
            drop_leftover_tables,
            reverse_code=migrations.RunPython.noop,
        ),
        migrations.CreateModel(
            name="OutstandingToken",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        primary_key=True, serialize=False
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                ("jti", models.CharField(max_length=255, unique=True)),
                ("token", models.TextField()),
                ("created_at", models.DateTimeField(blank=True, null=True)),
                ("expires_at", models.DateTimeField()),
            ],
            options={
                "verbose_name": "Outstanding Token",
                "verbose_name_plural": "Outstanding Tokens",
                "ordering": ("user",),
            },
        ),
        migrations.CreateModel(
            name="BlacklistedToken",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        primary_key=True, serialize=False
                    ),
                ),
                ("blacklisted_at", models.DateTimeField(auto_now_add=True)),
                (
                    "token",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="token_blacklist.OutstandingToken",
                    ),
                ),
            ],
            options={
                "verbose_name": "Blacklisted Token",
                "verbose_name_plural": "Blacklisted Tokens",
            },
        ),
    ]
