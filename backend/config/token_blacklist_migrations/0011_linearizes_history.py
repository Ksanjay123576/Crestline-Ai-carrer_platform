# State-only no-op: the final token_blacklist schema is created by
# 0001_initial (TiDB-compatible). This name is kept so existing
# databases with upstream migrations applied remain in sync.
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("token_blacklist", "0010_fix_migrate_to_bigautofield"),
    ]

    operations = []
