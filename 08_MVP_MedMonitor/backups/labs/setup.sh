#!/bin/sh
# Установка объектов лаб 7 и 8 (запуск внутри контейнера backup)
cd /backups/labs
export PGOPTIONS="-c client_min_messages=warning"
P="psql -X -q -v ON_ERROR_STOP=1"
echo "== Лаба 8: объекты в базе clinic =="
for f in 01_history 02_scalar_functions 03_search_and_reports 04_ssis_objects; do
  echo "  $f"; $P -d clinic -f lab8/$f.sql > /dev/null || exit 1
done
echo "== Лаба 7: учебная база medmon_lab (3 млн строк, несколько минут) =="
$P -d postgres -f lab7/00_create_db.sql > /dev/null || exit 1
for m in 001_schema 002_functions 003_care 004_assistant 005_seed; do
  echo "  $m"; $P -d medmon_lab -f migr/$m.sql > /dev/null || exit 1
done
for f in 01_generate_data 02_measure_tools 03_before 04_after 05_experiments; do
  echo "  $f"; $P -d medmon_lab -f lab7/$f.sql > results_$f.txt || exit 1
done
echo "== Готово =="
