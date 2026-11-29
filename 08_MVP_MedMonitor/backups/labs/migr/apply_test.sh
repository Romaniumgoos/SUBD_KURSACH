export PGPASSWORD=clinic
psql -h 127.0.0.1 -U clinic -d postgres -qc "DROP DATABASE IF EXISTS hometest" -c "CREATE DATABASE hometest" 2>/dev/null
for f in 001_schema.sql 002_functions.sql 003_care.sql 004_assistant.sql 005_seed.sql 006_timezone.sql; do PGTZ=Europe/Minsk psql -h 127.0.0.1 -U clinic -d hometest -v ON_ERROR_STOP=1 -q -1 -f $f >/dev/null || echo FAIL $f; done
