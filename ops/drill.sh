#!/usr/bin/env bash
# All database operations target a disposable local PostgreSQL instance.
set -euo pipefail
umask 077
work=$(mktemp -d)
export BACKUP_DIR="$work" GNUPGHOME="$work/keys" RESTORE_DB=sis_restore_drill
mkdir "$GNUPGHOME"
export PGUSER=postgres PGHOST=127.0.0.1 PGDATABASE=sis_demo SIS_LOCAL=1
unset PGSERVICE PGOPTIONS
PGPASSWORD=$(openssl rand -hex 32)
SIS_SECRET=$(openssl rand -hex 40)
export PGPASSWORD SIS_SECRET
DB_CONTAINER=$(docker run -d --rm --tmpfs /var/lib/postgresql/data -p 127.0.0.1::5432 -e POSTGRES_DB=sis_demo -e POSTGRES_PASSWORD="$PGPASSWORD" postgres:16)
export DB_CONTAINER
cleanup(){
 docker stop "$DB_CONTAINER" >/dev/null
 gpgconf --kill gpg-agent
 python -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$work"
}
trap cleanup EXIT
PGPORT=$(docker port "$DB_CONTAINER" 5432/tcp | cut -d: -f2)
export PGPORT
[[ "$PGPORT" =~ ^[0-9]+$ ]]
timeout 60 bash -c 'until docker exec "$DB_CONTAINER" pg_isready -q -h 127.0.0.1 -U postgres; do sleep 1; done'
python manage.py migrate --noinput
python manage.py seed_demo
python manage.py seed_demo
gpg --batch --pinentry-mode loopback --passphrase '' --quick-gen-key 'Synthetic backup drill' default default 1d
RECIPIENT=$(gpg --with-colons --list-keys | awk -F: '/^fpr:/{print $10;exit}')
export RECIPIENT
compare_report(){
 python manage.py shell --verbosity 0 -c '
import os
from django.contrib.auth.hashers import make_password
from django.test import Client
from sis.models import Staff, Student, Session, Bucket, Enrollment, Audit
if os.environ["PGDATABASE"]=="sis_demo":
    Staff.objects.create(username="registrar",role="registrar",password=make_password(os.environ["SIS_SECRET"]))
else:
    assert not Session.objects.exists() and not Bucket.objects.exists()
    assert Audit.objects.filter(action="report").count()==2
student=Student.objects.get(admission="DEMO01")
enrollment=Enrollment.objects.get(student=student)
client=Client(HTTP_HOST="localhost")
assert client.post("/api/v1/login",{"username":"registrar","password":os.environ["SIS_SECRET"]},content_type="application/json").status_code==200
report=client.get(f"/api/v1/students/{student.pk}/report",{"enrollment":enrollment.pk}).json()
assert report["counts"]=={"present":1} and report["data"][0]["points"]=="85.25"
print(report)
'
}
counts(){
 python manage.py shell --verbosity 0 -c '
from sis.models import Staff, Student, Group, Enrollment, Attendance, Assessment, Score, Audit
for model in (Staff, Student, Group, Enrollment, Attendance, Assessment, Score, Audit):
    print(model.__name__, model.objects.count())
'
}
compare_report > "$work/before"
DRILL_PASSWORD=$(openssl rand -hex 24)
export DRILL_PASSWORD
python manage.py shell --verbosity 0 -c 'from ops.milestone_journey import journey; journey()' > "$work/journey-before"
counts > "$work/source-counts"
archive=$(bash ops/backup.sh)
python ops/backup_status.py
python manage.py ops_snapshot
head -c 128 "$archive" > "$work/corrupt"
if bash ops/restore.sh "$work/corrupt"; then echo "Corrupt archive accepted" >&2; exit 1; fi
# Reuse the same target. Creation can only succeed if corruption left it absent.
started=$SECONDS
bash ops/restore.sh "$archive"
PGDATABASE="$RESTORE_DB" counts > "$work/restored-counts"
diff -u "$work/source-counts" "$work/restored-counts"
cat "$work/restored-counts"
PGDATABASE="$RESTORE_DB" compare_report > "$work/after"
cmp "$work/before" "$work/after"

echo "Report matched. Audit retained. Sessions and limits excluded."
runtime_pass=$(openssl rand -hex 24)
docker exec -i "$DB_CONTAINER" psql -U postgres -d "$RESTORE_DB" -v ON_ERROR_STOP=1 -v pass="$runtime_pass" << 'SQL'
CREATE ROLE sis_runtime WITH LOGIN PASSWORD :'pass';
SQL
docker exec -i "$DB_CONTAINER" psql -U postgres -d "$RESTORE_DB" -v ON_ERROR_STOP=1 < ops/runtime.sql
PGUSER=sis_runtime PGPASSWORD="$runtime_pass" PGDATABASE="$RESTORE_DB" python manage.py shell --verbosity 0 -c '
import os
from django.db import ProgrammingError, connection, transaction
from django.test import Client
from sis.models import Enrollment, Student
client = Client(HTTP_HOST="localhost")
assert client.get("/healthz").status_code == 200
assert client.get("/readyz").status_code == 200
assert client.post("/api/v1/login", {"username": "registrar", "password": os.environ["SIS_SECRET"]}, content_type="application/json").status_code == 200
student = Student.objects.get(admission="DEMO01")
enrollment = Enrollment.objects.get(student=student)
report = client.get(f"/api/v1/students/{student.pk}/report", {"enrollment": enrollment.pk}).json()
assert report["counts"] == {"present": 1} and report["data"][0]["points"] == "85.25"
assert client.post("/api/v1/logout", {}, content_type="application/json").status_code == 204
for stmt in (
    "UPDATE sis_audit SET target = 0",
    "DELETE FROM sis_audit",
    "DELETE FROM sis_student",
):
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(stmt)
        raise AssertionError(f"Expected denial for {stmt}")
    except ProgrammingError:
        pass
'
echo "Runtime least-privilege grants verified on restored database."

PGUSER=sis_runtime PGPASSWORD="$runtime_pass" PGDATABASE="$RESTORE_DB" python manage.py shell --verbosity 0 -c 'from ops.milestone_journey import journey; journey()' > "$work/journey-after"
cmp "$work/journey-before" "$work/journey-after"
echo "M1-M6 API report and audit writes matched after recovery as sis_runtime."
elapsed=$((SECONDS-started))
echo "Restore through reconciliation: ${elapsed}s"
((elapsed <= 7200))
