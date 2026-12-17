import json
import os
import subprocess
import sys


def test_personal_postgresql_environment_cannot_select_database() -> None:
    environment = dict(os.environ)
    for name in ("DB_HOST", "DB_PORT", "DB_USER", "DB_NAME", "DB_PASSWORD"):
        environment.pop(name, None)
    environment.update(
        DJANGO_SECRET_KEY="isolated-settings-test-only",
        PGHOST="unrelated.invalid",
        PGPORT="65530",
        PGUSER="unrelated_user",
        PGDATABASE="unrelated_database",
        PGPASSWORD="unrelated-test-password",
    )
    code = (
        "import json; from django_project_orelskiy import settings; "
        "db=settings.DATABASES['default']; assert db['PASSWORD']==''; "
        "print(json.dumps({k:db[k] for k in ('HOST','PORT','USER','NAME')}))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout) == {
        "HOST": "127.0.0.1",
        "PORT": "55432",
        "USER": "web_lab",
        "NAME": "web_practice2",
    }
