"""Генератор демонстрационных данных одной семьи (005_seed.sql).
Запуск: python gen_seed.py > 005_seed.sql

Все даты задаются относительно момента загрузки базы (LOCALTIMESTAMP), поэтому
в любой день развертывания у семьи «свежая» история за 30 суток. Данные
подобраны так, чтобы правила помощника сработали на понятных примерах:
у отца растет давление и вес, у мамы высокий сахар после ужина,
у бабушки снизилась активность и пропускаются вечерние дозы.
"""
import random, math

R = random.Random(2026)
out = []
w = out.append
q = lambda s: "NULL" if s is None else "'" + str(s).replace("'", "''") + "'"
DAYS = 30


def ago(minutes):
    """Момент на minutes минут раньше загрузки базы."""
    return f"(LOCALTIMESTAMP(0) - interval '{int(minutes)} minutes')"


def day_at(day, hour, minute=0):
    """Время hh:mm в день day (0 – сегодня, -1 – вчера …)."""
    return f"(date_trunc('day', LOCALTIMESTAMP) + interval '{day} days {hour} hours {minute} minutes')"


w("-- Демонстрационные данные MedMonitor Home (сгенерировано gen_seed.py)")

# ------------------------------------------------------------ учетные записи
# пароль у всех – Passw0rd!
USERS = [  # логин, email, телефон, роль
    ("alexey", "alexey.rogal@mail.by", "+375291234567", "ADMIN"),
    ("sergey", "sergey.rogal@mail.by", "+375292345678", "PATIENT"),
    ("galina", "galina.rogal@mail.by", "+375293456789", "PATIENT"),
    ("anna", "anna.kovalchuk@mail.by", "+375174567890", "PATIENT"),
    ("ivanova.doc", "ivanova@polyclinic10.by", "+375172001010", "DOCTOR"),
]
w("INSERT INTO users(username, password_hash, email, phone, role, created_at) VALUES\n" + ",\n".join(
    f"({q(u)}, crypt('Passw0rd!', gen_salt('bf', 8)), {q(e)}, {q(p)}, '{r}', {ago(60 * 24 * 90)})"
    for u, e, p, r in USERS) + ";")
uid = lambda login: f"(SELECT id FROM users WHERE username = {q(login)})"

# члены семьи: id 1–4 (порядок вставки)
MEMBERS = [  # логин, фамилия, имя, отчество, кем приходится, дата рождения, пол, адрес, особенности
    ("alexey", "Рогаль", "Алексей", "Сергеевич", "глава семьи", "1985-03-14", "M", "г. Минск, ул. Гикало, 9-41", ""),
    ("sergey", "Рогаль", "Сергей", "Петрович", "отец", "1958-07-02", "M", "г. Минск, ул. Сурганова, 6-12",
     "Аллергия на пенициллин"),
    ("galina", "Рогаль", "Галина", "Ивановна", "мать", "1962-11-23", "F", "г. Минск, ул. Сурганова, 6-12", ""),
    ("anna", "Ковальчук", "Анна", "Михайловна", "бабушка", "1939-05-10", "F", "г. Минск, ул. Мележа, 5-3",
     "Живет одна; плохо слышит — звонить громко, лучше видеозвонком"),
]
w("INSERT INTO patients(user_id, last_name, first_name, middle_name, relation, birth_date, gender, address, notes) VALUES\n"
  + ",\n".join(f"({uid(m[0])}, {q(m[1])}, {q(m[2])}, {q(m[3])}, {q(m[4])}, '{m[5]}', '{m[6]}', {q(m[7])}, {q(m[8])})"
               for m in MEMBERS) + ";")
ALEX, FATHER, MOTHER, GRAN = 1, 2, 3, 4

w("INSERT INTO doctors(user_id, first_name, last_name, specialization, workplace, license_number) VALUES "
  f"({uid('ivanova.doc')}, 'Ирина', 'Иванова', 'Врач общей практики', '10-я городская поликлиника г. Минска', 'BY-ВОП-2011-0457');")
w("INSERT INTO patient_doctor(patient_id, doctor_id, assigned_at) SELECT id, 1, "
  f"{ago(60 * 24 * 80)} FROM patients;")

# ------------------------------------------------------------ заболевания
CONDS = [(FATHER, "I10", "Артериальная гипертензия II ст.", 3650), (FATHER, "I20.8", "Стенокардия напряжения, ФК II", 1500),
         (FATHER, "E78.0", "", 1200), (MOTHER, "E11.9", "Целевой HbA1c < 7,5 %", 2400), (MOTHER, "E03.9", "", 4000),
         (GRAN, "I48.9", "Постоянная форма, антикоагулянт", 1100), (GRAN, "I10", "", 7300)]
w("INSERT INTO patient_conditions(patient_id, icd10_code, note, onset_date, created_at) VALUES\n" + ",\n".join(
    f"({p}, '{c}', {q(n)}, CURRENT_DATE - {d}, {ago(60 * 24 * 80)})" for p, c, n, d in CONDS) + ";")

# индивидуальные нормы: у Алексея пульс при тренировках, у мамы целевой сахар, у бабушки давление
w("INSERT INTO medical_thresholds(patient_id, metric_code, min_value, max_value, set_by, valid_from) VALUES "
  f"({ALEX}, 'PULSE', 45, 175, {uid('alexey')}, {ago(60 * 24 * 60)}), "
  f"({MOTHER}, 'GLUCOSE', 4.0, 10.0, {uid('ivanova.doc')}, {ago(60 * 24 * 60)}), "
  f"({GRAN}, 'BP_SYS', 100, 150, {uid('ivanova.doc')}, {ago(60 * 24 * 60)});")

# ------------------------------------------------------------ справочник лекарств и расходников
PRODUCTS = [  # код, наименование, категория, форма, дозировка, в упаковке, ед., АТХ, цена BYN
    ("LIS-10", "Лизиноприл", "Лекарство", "таблетки", "10 мг", 30, "таб.", "C09AA03", 6.80),
    ("BIS-5", "Бисопролол", "Лекарство", "таблетки", "5 мг", 30, "таб.", "C07AB07", 7.45),
    ("ATO-20", "Аторвастатин", "Лекарство", "таблетки", "20 мг", 30, "таб.", "C10AA05", 12.90),
    ("ASA-75", "Ацетилсалициловая кислота", "Лекарство", "таблетки кишечнорастворимые", "75 мг", 30, "таб.", "B01AC06", 4.20),
    ("MET-1000", "Метформин", "Лекарство", "таблетки", "1000 мг", 60, "таб.", "A10BA02", 9.15),
    ("LEV-50", "Левотироксин натрия", "Лекарство", "таблетки", "50 мкг", 50, "таб.", "H03AA01", 5.60),
    ("API-5", "Апиксабан", "Лекарство", "таблетки", "5 мг", 60, "таб.", "B01AF02", 74.30),
    ("AML-5", "Амлодипин", "Лекарство", "таблетки", "5 мг", 30, "таб.", "C08CA01", 5.10),
    ("IND-15", "Индапамид", "Лекарство", "таблетки ретард", "1,5 мг", 30, "таб.", "C03BA11", 6.25),
    ("NTG-05", "Нитроглицерин", "Лекарство", "таблетки подъязычные", "0,5 мг", 40, "таб.", "C01DA02", 3.40),
    ("PAR-500", "Парацетамол", "Лекарство", "таблетки", "500 мг", 20, "таб.", "N02BE01", 1.95),
    ("IBU-200", "Ибупрофен", "Лекарство", "таблетки", "200 мг", 20, "таб.", "M01AE01", 3.10),
    ("CET-10", "Цетиризин", "Лекарство", "таблетки", "10 мг", 10, "таб.", "R06AE07", 4.75),
    ("OME-20", "Омепразол", "Лекарство", "капсулы", "20 мг", 30, "капс.", "A02BC01", 5.30),
    ("VTD-1000", "Колекальциферол (витамин D3)", "Лекарство", "капсулы", "1000 МЕ", 60, "капс.", "A11CC05", 14.80),
    ("TST-ACC50", "Тест-полоски Accu-Chek Active", "Расходник", "тест-полоски", "", 50, "шт.", None, 32.50),
    ("LNC-200", "Ланцеты Accu-Chek Softclix", "Расходник", "ланцеты", "", 200, "шт.", None, 21.90),
    ("BAT-AA4", "Батарейки AA для тонометра", "Расходник", "батарейки", "", 4, "шт.", None, 6.40),
    ("CUF-M", "Манжета для тонометра 22–32 см", "Расходник", "манжета", "", 1, "шт.", None, 29.00),
    ("OMR-M2", "Тонометр Omron M2 Intelli IT (Bluetooth)", "Прибор", "автоматический тонометр", "", 1, "шт.", None, 189.00),
    ("ACC-GLU", "Глюкометр Accu-Chek Instant (Bluetooth)", "Прибор", "глюкометр", "", 1, "шт.", None, 74.00),
    ("PUL-OX", "Пульсоксиметр напалечный", "Прибор", "пульсоксиметр", "", 1, "шт.", None, 45.00),
    ("THM-IR", "Термометр инфракрасный", "Прибор", "термометр", "", 1, "шт.", None, 52.00),
    ("SCL-BT", "Весы напольные с Bluetooth", "Прибор", "весы", "", 1, "шт.", None, 96.00),
]
w("INSERT INTO products(code, name, category, form, strength, pack_size, unit, atc_code, price) VALUES\n" + ",\n".join(
    f"('{c}', {q(n)}, '{cat}', {q(f)}, {q(s)}, {ps}, '{u}', {q(atc)}, {pr:.2f})"
    for c, n, cat, f, s, ps, u, atc, pr in PRODUCTS) + ";")
prod = lambda code: f"(SELECT id FROM products WHERE code = '{code}')"
price = {p[0]: p[8] for p in PRODUCTS}

# ------------------------------------------------------------ назначения
# пациент, препарат (код), название, дозировка, времена, указания, назначил, начало (дней назад)
RX = [
    (FATHER, "LIS-10", "Лизиноприл", "10 мг", ["08:00"], "Утром, контролировать давление", "ivanova.doc", 400),
    (FATHER, "BIS-5", "Бисопролол", "5 мг", ["08:00"], "Утром до еды; при пульсе ниже 55 – позвонить врачу", "ivanova.doc", 400),
    (FATHER, "ATO-20", "Аторвастатин", "20 мг", ["21:00"], "Вечером, после ужина", "ivanova.doc", 300),
    (FATHER, "ASA-75", "Ацетилсалициловая кислота", "75 мг", ["13:00"], "После обеда", "ivanova.doc", 300),
    (MOTHER, "MET-1000", "Метформин", "1000 мг", ["08:00", "20:00"], "Во время еды", "ivanova.doc", 900),
    (MOTHER, "LEV-50", "Левотироксин натрия", "50 мкг", ["07:00"], "Натощак, за 30 минут до завтрака", "ivanova.doc", 1500),
    (GRAN, "API-5", "Апиксабан", "5 мг", ["08:00", "20:00"], "Строго по времени, не пропускать!", "ivanova.doc", 600),
    (GRAN, "AML-5", "Амлодипин", "5 мг", ["09:00"], "Утром", "ivanova.doc", 600),
    (ALEX, "VTD-1000", "Колекальциферол (витамин D3)", "1000 МЕ", ["09:00"], "Курс 2 месяца", "alexey", 20),
]
ATC = {p[0]: p[7] for p in PRODUCTS}
for i, (pid, code, name, dose, times, instr, by, start) in enumerate(RX):
    end = "CURRENT_DATE + 40" if code == "VTD-1000" else "NULL"
    w("INSERT INTO prescriptions(patient_id, prescribed_by, product_id, drug_name, dosage, instructions, intake_times, "
      f"start_date, end_date, atc_code, created_at) VALUES ({pid}, {uid(by)}, {prod(code)}, {q(name)}, {q(dose)}, {q(instr)}, "
      f"ARRAY[{','.join(q(t) for t in times)}]::time[], CURRENT_DATE - {start}, {end}, {q(ATC[code])}, "
      f"{ago(60 * 24 * min(start, 60))});")
# завершенный курс: антибиотик у бабушки в прошлом месяце
w(f"INSERT INTO prescriptions(patient_id, prescribed_by, product_id, drug_name, dosage, instructions, intake_times, start_date, "
  f"end_date, status, created_at, closed_at) VALUES ({GRAN}, {uid('ivanova.doc')}, NULL, 'Цефуроксим', '500 мг', "
  f"'Курс 7 дней после еды', ARRAY['08:00','20:00']::time[], CURRENT_DATE - 26, CURRENT_DATE - 20, 'COMPLETED', "
  f"{ago(60 * 24 * 26)}, {ago(60 * 24 * 19)});")

# история приема за 14 суток: у отца и мамы высокая приверженность,
# у бабушки последние 7 дней пропускается вечерний Апиксабан
intakes = []
for i, (pid, code, name, dose, times, instr, by, start) in enumerate(RX):
    rx_id = i + 1
    for d in range(14, -1, -1):
        for t in times:
            hh, mm = map(int, t.split(":"))
            if code == "API-5" and hh == 20 and d <= 7:
                st = "MISSED" if R.random() < 0.7 else "TAKEN"
            else:
                st = "TAKEN" if R.random() < (0.95 if pid != GRAN else 0.88) else R.choice(["MISSED", "SKIPPED"])
            delay = R.randint(0, 40)
            marked = f"{day_at(-d, hh, mm)} + interval '{delay} minutes'" if st != "MISSED" else "NULL"
            intakes.append(f"({rx_id}, {day_at(-d, hh, mm)}, '{st}', {marked}, {day_at(-d, hh, mm)})")
w("INSERT INTO medication_intakes(prescription_id, scheduled_at, status, marked_at, reminded_at)\n"
  "SELECT v.rx, v.at, v.st::intake_status, v.marked, v.rem FROM (VALUES\n" + ",\n".join(intakes) +
  ") AS v(rx, at, st, marked, rem) WHERE v.at + interval '2 hours' <= LOCALTIMESTAMP "
  "ON CONFLICT (prescription_id, scheduled_at) DO UPDATE SET status = EXCLUDED.status, "
  "marked_at = EXCLUDED.marked_at, reminded_at = EXCLUDED.reminded_at;")
w("SELECT plan_intakes(2);")

# ------------------------------------------------------------ аптечка
STOCK = [(FATHER, "LIS-10", 24), (FATHER, "BIS-5", 4), (FATHER, "ATO-20", 41), (FATHER, "ASA-75", 18),
         (FATHER, "NTG-05", 36), (MOTHER, "MET-1000", 52), (MOTHER, "LEV-50", 37), (MOTHER, "TST-ACC50", 31),
         (MOTHER, "LNC-200", 120), (GRAN, "API-5", 9), (GRAN, "AML-5", 26), (ALEX, "VTD-1000", 38),
         (ALEX, "PAR-500", 14), (ALEX, "IBU-200", 9)]
w("INSERT INTO medicine_stock(patient_id, product_id, quantity, min_days, updated_at) VALUES\n" + ",\n".join(
    f"({p}, {prod(c)}, {n}, {7 if c == 'API-5' else 5}, {ago(R.randint(60, 600))})" for p, c, n in STOCK) + ";")

# история заказов: три полученных заказа, один в пути, корзина главы семьи
ORDERS = [  # дней назад, статус, аптека, позиции (код, кому, упаковок)
    (27, "RECEIVED", "Белфармация, аптека №12", [("MET-1000", MOTHER, 2), ("TST-ACC50", MOTHER, 1), ("LEV-50", MOTHER, 1)]),
    (19, "RECEIVED", "Белфармация, аптека №12", [("API-5", GRAN, 1), ("AML-5", GRAN, 1), ("PAR-500", ALEX, 1)]),
    (9, "RECEIVED", "Аптека «Планета здоровья»", [("LIS-10", FATHER, 1), ("ATO-20", FATHER, 2), ("ASA-75", FATHER, 1),
                                                  ("VTD-1000", ALEX, 1)]),
    (1, "PLACED", "Белфармация, аптека №12", [("LNC-200", MOTHER, 1), ("BAT-AA4", FATHER, 1)]),
]
for k, (d, st, ph, items) in enumerate(ORDERS):
    oid = k + 1
    rec = f"{ago(60 * 24 * d - 300)}" if st == "RECEIVED" else "NULL"
    w(f"INSERT INTO pharmacy_orders(created_by, status, pharmacy, created_at, placed_at, received_at) VALUES "
      f"({uid('alexey')}, 'CART', {q(ph)}, {ago(60 * 24 * d + 30)}, NULL, NULL);")
    w("INSERT INTO pharmacy_order_items(order_id, product_id, patient_id, quantity, unit_price) VALUES " + ", ".join(
        f"({oid}, {prod(c)}, {p}, {n}, {price[c]:.2f})" for c, p, n in items) + ";")
    # статус меняется после наполнения: триггер получения пополняет аптечку только для свежих заказов,
    # поэтому исторические заказы помечаются полученными напрямую (остатки заданы выше)
    w(f"ALTER TABLE pharmacy_orders DISABLE TRIGGER pharmacy_orders_received;")
    w(f"UPDATE pharmacy_orders SET status = '{st}', placed_at = {ago(60 * 24 * d)}, received_at = {rec} WHERE id = {oid};")
    w(f"ALTER TABLE pharmacy_orders ENABLE TRIGGER pharmacy_orders_received;")
w(f"INSERT INTO pharmacy_orders(created_by, status, pharmacy) VALUES ({uid('alexey')}, 'CART', '');")
w(f"INSERT INTO pharmacy_order_items(order_id, product_id, patient_id, quantity, unit_price) VALUES "
  f"(5, {prod('TST-ACC50')}, {MOTHER}, 1, {price['TST-ACC50']:.2f});")

# ------------------------------------------------------------ устройства
DEVICES = [  # пациент, UID, модель, ключ
    (ALEX, "WEAR-7001", "Google Pixel Watch 2", "devkey000001"),
    (FATHER, "WEAR-7002", "Samsung Galaxy Watch6", "devkey000002"),
    (GRAN, "WEAR-7004", "Samsung Galaxy Watch5", "devkey000004"),
    (FATHER, "HC-PHONE-2", "Телефон: Health Connect (тонометр Omron)", "hcphone00002"),
    (MOTHER, "HC-PHONE-3", "Телефон: Health Connect (глюкометр Accu-Chek)", "hcphone00003"),
]
w("INSERT INTO wearable_devices(patient_id, device_uid, api_key_hash, model, registered_at, last_seen_at) VALUES\n" + ",\n".join(
    f"({p}, '{u}', crypt('{k}', gen_salt('bf', 8)), {q(m)}, {ago(60 * 24 * 70)}, {ago(R.randint(2, 14))})"
    for p, u, m, k in DEVICES) + ";")

# ------------------------------------------------------------ поток часов: пульс, SpO2, шаги (каждые 15 минут)
WATCH = {ALEX: dict(base=64, night=54, walk=1.6, dev="WEAR-7001"),
         FATHER: dict(base=73, night=63, walk=0.8, dev="WEAR-7002"),
         GRAN: dict(base=78, night=68, walk=0.45, dev="WEAR-7004")}
rows = []
for pid, c in WATCH.items():
    steps, day = 0, None
    for k in range((DAYS + 1) * 96):           # 15-минутная сетка от полуночи 30 суток назад до конца сегодняшнего дня
        tday, tmin = divmod(k, 96)
        hour = (tmin * 15) / 60
        if day != tday:
            steps, day = 0, tday
        days_left = DAYS - tday                  # 0 – сегодня, 1 – вчера …
        asleep = hour < 6.5 or hour >= 23
        walk = c["walk"]
        if pid == GRAN and 1 <= days_left <= 3:
            walk *= 0.3                          # бабушка мало двигается последние 3 дня
        if not asleep:
            steps += int(R.expovariate(1 / 140) * walk)
            if pid == ALEX and hour in (7.0, 7.25, 7.5) and tday % 2 == 0:
                steps += 1400                    # пробежка через день
        base = c["night"] if asleep else c["base"]
        if pid == GRAN and asleep and days_left <= 3 and hour < 6.5:
            base += 9                            # у бабушки вырос ночной пульс
        pulse = int(base + R.gauss(0, 3) + (6 if not asleep and R.random() < 0.15 else 0))
        if pid == ALEX and hour in (7.0, 7.25, 7.5) and tday % 2 == 0:
            pulse = R.randint(138, 162)          # тренировка – в пределах индивидуальной нормы
        if pid == FATHER and R.random() < 0.004:
            pulse = R.randint(104, 118)
        spo2 = min(100, int(round(R.gauss(97 if pid != GRAN else 96.2, 0.8))))
        rows.append((pid, c["dev"], pulse, spo2, steps, tday, tmin * 15))
vals = []
for pid, dev, pulse, spo2, steps, tday, tmin in rows:
    vals.append(f"({pid}, '{dev}', {pulse}, {spo2}, {steps}, {day_at(tday - DAYS, 0, tmin)})")
for i in range(0, len(vals), 800):
    w("INSERT INTO iot_logs(patient_id, device_id, pulse_bpm, spo2_percent, steps, recorded_at, received_at)\n"
      "SELECT v.p, v.d, v.pl, v.s, v.st, v.t, v.t + interval '40 seconds' FROM (VALUES\n" + ",\n".join(vals[i:i + 800]) +
      ") AS v(p, d, pl, s, st, t) WHERE v.t <= LOCALTIMESTAMP;")

# ------------------------------------------------------------ журнал показателей: приборы, дневник, расширенные датчики
vs = []
def vit(pid, code, val, day, hh, mm, src, dev=None, by=None, note=None):
    who = uid(by) if src == "MANUAL" else "NULL"
    # измерение «сегодня в 07:00» при загрузке ночью не должно оказаться в будущем
    at = day_at(day, hh, mm) if day < 0 else f"LEAST(LOCALTIMESTAMP - interval '{120 + hh * 60 + mm} seconds', {day_at(day, hh, mm)})"
    vs.append(f"({pid}, '{code}', {val}, {at}, '{src}', {q(dev)}, {who}, {q(note)})")

# отец: тонометр утром и вечером; последние 7 дней давление растет, утром выше вечернего
for d in range(DAYS, -1, -1):
    trend = max(0, 7 - d) * 3.2                     # рост ~3 мм рт. ст. в сутки последнюю неделю
    for hh, extra in ((7, 12), (20, -6)):
        if R.random() < 0.07:
            continue
        mm = R.randint(5, 40)
        s = int(R.gauss(130 + extra + trend, 4)); dd = int(R.gauss(82 + extra / 3 + trend / 3, 3))
        vit(FATHER, "BP_SYS", s, -d, hh, mm, "DEVICE", "HC-PHONE-2")
        vit(FATHER, "BP_DIA", dd, -d, hh, mm, "DEVICE", "HC-PHONE-2")
        vit(FATHER, "PULSE", int(R.gauss(68, 4)), -d, hh, mm, "DEVICE", "HC-PHONE-2")
# отец: вес еженедельно, последние 3 дня – ежедневно с прибавкой
for d in (28, 21, 14, 7):
    vit(FATHER, "WEIGHT", round(R.gauss(84.0, 0.2), 1), -d, 7, 0, "MANUAL", by="sergey")
for d, wt in ((3, 84.1), (2, 84.3), (1, 85.4), (0, 86.5)):
    vit(FATHER, "WEIGHT", wt, -d, 7, 2, "MANUAL", by="sergey", note="отекают ноги к вечеру" if d == 0 else None)
# мама: глюкометр натощак и после ужина; последнюю неделю после ужина часто выше 10
for d in range(DAYS, -1, -1):
    vit(MOTHER, "GLUCOSE", round(R.gauss(6.4, 0.4), 1), -d, 7, R.randint(0, 25), "DEVICE", "HC-PHONE-3", note="натощак")
    if R.random() < 0.85:
        hi = d <= 7 and R.random() < 0.75
        g = round(R.gauss(11.2 if hi else 8.4, 0.4), 1)
        vit(MOTHER, "GLUCOSE", g, -d, 21, R.randint(0, 40), "DEVICE", "HC-PHONE-3", note="после еды")
for d in range(DAYS, -1, -3):
    vit(MOTHER, "BP_SYS", int(R.gauss(128, 5)), -d, 9, 10, "MANUAL", by="galina")
    vit(MOTHER, "BP_DIA", int(R.gauss(80, 3)), -d, 9, 10, "MANUAL", by="galina")
for d in (28, 14, 0):
    vit(MOTHER, "WEIGHT", round(R.gauss(71.5, 0.3), 1), -d, 7, 40, "MANUAL", by="galina")
# бабушка: давление измеряет Алексей при визитах (дневник), простуда две недели назад
for d in range(DAYS, -1, -2):
    vit(GRAN, "BP_SYS", int(R.gauss(138, 6)), -d, 18, 30, "MANUAL", by="alexey", note="измерял при визите" if d % 6 == 0 else None)
    vit(GRAN, "BP_DIA", int(R.gauss(84, 4)), -d, 18, 30, "MANUAL", by="alexey")
for k, t in enumerate((37.8, 38.2, 37.4, 36.9, 36.6)):
    vit(GRAN, "TEMP", t, -(16 - k), 19, 0, "MANUAL", by="alexey", note="насморк, кашель" if k == 0 else None)
# Алексей: вес раз в неделю
for d in (28, 21, 14, 7, 0):
    vit(ALEX, "WEIGHT", round(R.gauss(78.2, 0.3), 1), -d, 8, 0, "MANUAL", by="alexey")
# анализы из лаборатории (вносит семья по бланку)
LABS = [(FATHER, "CHOL", 6.1, 12), (FATHER, "LDL", 3.8, 12), (FATHER, "CREAT", 98, 12), (FATHER, "HGB", 141, 12),
        (MOTHER, "HBA1C", 7.4, 20), (MOTHER, "TSH", 3.1, 20), (MOTHER, "HGB", 128, 20), (MOTHER, "CHOL", 5.0, 20),
        (GRAN, "HGB", 112, 25), (GRAN, "CREAT", 118, 25), (ALEX, "CHOL", 5.4, 40), (ALEX, "HGB", 152, 40)]
# предыдущие сдачи (3 и 6 месяцев назад) — для графика динамики анализа
LAB_PREV = {(FATHER, "CHOL"): (6.6, 6.4), (FATHER, "LDL"): (4.2, 4.0), (FATHER, "CREAT"): (92, 95), (FATHER, "HGB"): (144, 143),
            (MOTHER, "HBA1C"): (8.2, 7.8), (MOTHER, "TSH"): (4.6, 3.6), (MOTHER, "HGB"): (131, 129), (MOTHER, "CHOL"): (5.3, 5.1),
            (GRAN, "HGB"): (124, 118), (GRAN, "CREAT"): (102, 109), (ALEX, "CHOL"): (5.6, 5.5), (ALEX, "HGB"): (150, 151)}
for pid, code, v, d in LABS:
    v6, v3 = LAB_PREV[(pid, code)]
    vit(pid, code, v6, -(d + 182), 10, 0, "MANUAL", by="alexey", note="бланк лаборатории «Синэво»")
    vit(pid, code, v3, -(d + 91), 10, 0, "MANUAL", by="alexey", note="бланк лаборатории «Синэво»")
    vit(pid, code, v, -d, 10, 0, "MANUAL", by="alexey", note="бланк лаборатории «Синэво»")
# расширенные датчики часов отца (Galaxy Watch): вариабельность пульса и температура кожи каждые 2 часа,
# частота дыхания во сне; суточная активность со всех часов
for d in range(DAYS, -1, -1):
    for hh in range(0, 24, 2):
        vit(FATHER, "HRV", int(max(8, R.gauss(34 if hh < 6 else 26, 5))), -d, hh, 30, "WATCH", "WEAR-7002")
        vit(FATHER, "SKIN_TEMP", round(R.gauss(33.5 if hh < 7 else 32.7, 0.3), 1), -d, hh, 30, "WATCH", "WEAR-7002")
        if hh < 6:
            vit(FATHER, "RESP_RATE", int(R.gauss(15, 1.2)), -d, hh, 30, "WATCH", "WEAR-7002")
for pid, c in WATCH.items():
    for d in range(DAYS, 0, -1):
        act = c["walk"] * (0.3 if pid == GRAN and d <= 3 else 1) * R.uniform(0.8, 1.2)
        vit(pid, "CALORIES", int(1500 + 700 * act), -d, 23, 55, "WATCH", c["dev"])
        vit(pid, "DISTANCE", round(5.5 * act, 2), -d, 23, 55, "WATCH", c["dev"])
        vit(pid, "FLOORS", max(0, int(R.gauss(9 * act, 2))), -d, 23, 55, "WATCH", c["dev"])
for i in range(0, len(vs), 600):
    w("INSERT INTO vital_signs(patient_id, type_code, value, recorded_at, received_at, source, device_id, entered_by, note)\n"
      "SELECT v.p, v.c, v.val, v.t, v.t + interval '30 seconds', v.s::vital_source, v.d, v.u::int, v.n FROM (VALUES\n"
      + ",\n".join(vs[i:i + 600]) + ") AS v(p, c, val, t, s, d, u, n) WHERE v.t <= LOCALTIMESTAMP;")

# ------------------------------------------------------------ оповещения: история обработана
# старше суток – подтверждены членом семьи и приняты главой семьи (критические – врачом)
w("UPDATE alerts SET patient_seen_at = created_at + interval '20 minutes' WHERE created_at < LOCALTIMESTAMP - interval '1 day';")
w("UPDATE alerts SET acknowledged_by = CASE WHEN level = 'CRITICAL' THEN "
  f"{uid('ivanova.doc')} ELSE {uid('alexey')} END, "
  "acknowledged_at = created_at + interval '35 minutes' + (id % 40) * interval '1 minute' "
  "WHERE created_at < LOCALTIMESTAMP - interval '1 day';")
# более свежие оповещения: член семьи ознакомился, но меры еще не приняты
w("UPDATE alerts SET patient_seen_at = created_at + interval '10 minutes' "
  "WHERE patient_seen_at IS NULL AND created_at < LOCALTIMESTAMP - interval '3 hours' AND id % 2 = 0;")
w("UPDATE alerts SET escalation_level = 1, escalated_at = created_at + interval '15 minutes' "
  "WHERE escalation_level = 0 AND patient_seen_at IS NULL AND level >= 'MEDIUM' "
  "AND created_at < LOCALTIMESTAMP - interval '15 minutes';")

# ------------------------------------------------------------ советы врача и история помощника
w("INSERT INTO assistant_insights(patient_id, rule_code, author_id, level, title, message, advice, created_at, status, status_at, status_by) VALUES "
  f"({FATHER}, NULL, {uid('ivanova.doc')}, 'LOW', 'Рекомендация врача: давление', "
  "'Измерять давление утром до приема лекарств и вечером, записывать в дневник автоматически с тонометра.', "
  f"'Ограничить соль до 5 г в сутки, ходьба 30 минут ежедневно.', {ago(60 * 24 * 18)}, 'SEEN', {ago(60 * 24 * 17)}, {uid('sergey')}), "
  f"({MOTHER}, NULL, {uid('ivanova.doc')}, 'LOW', 'Рекомендация врача: сахар', "
  "'Целевой уровень глюкозы — 4–10 ммоль/л, HbA1c — ниже 7,5 %. Измерять сахар натощак и через 2 часа после ужина.', "
  f"'Ужин не позднее 19:30, без сладкого и белого хлеба.', {ago(60 * 24 * 30)}, 'SEEN', {ago(60 * 24 * 29)}, {uid('galina')}), "
  f"({MOTHER}, 'STOCK_LOW', NULL, 'MEDIUM', 'Заканчивается Метформин: Галина Ивановна (мать)', "
  "'В аптечке осталось 8 таб. — примерно на 4 дн. приема.', 'Добавьте лекарство в корзину и оформите заказ заранее.', "
  f"{ago(60 * 24 * 28)}, 'DONE', {ago(60 * 24 * 27)}, {uid('alexey')}), "
  f"({GRAN}, 'FEVER', NULL, 'HIGH', 'Держится температура: Анна Михайловна (бабушка)', "
  "'Температура 37,5 °C и выше держится 2 дня (максимум 38,2 °C).', 'Вызовите врача на дом.', "
  f"{ago(60 * 24 * 15)}, 'DONE', {ago(60 * 24 * 15 - 90)}, {uid('alexey')}), "
  f"({FATHER}, 'RESTING_HR', NULL, 'MEDIUM', 'Ночной пульс вырос: Сергей Петрович (отец)', "
  "'Средний пульс во сне за последние 3 ночи 70 уд/мин, обычно — 63.', 'Спросите о самочувствии.', "
  f"{ago(60 * 24 * 22)}, 'DISMISSED', {ago(60 * 24 * 22 - 200)}, {uid('alexey')});")
# врач уже назначил антибиотик бабушке по выводу помощника (курс завершен) – в журнале аудита
AUDIT = [("alexey", "LOGIN", "users", None, "Вход в систему", 1), ("ivanova.doc", "ADD_RECOMMENDATION", "assistant_insights", 1, "", 18),
         ("alexey", "ORDER_PLACED", "pharmacy_orders", 3, "Заказ в аптеку", 9), ("alexey", "ORDER_RECEIVED", "pharmacy_orders", 3, "", 8),
         ("sergey", "LOGIN", "users", None, "Вход в систему", 0), ("galina", "ADD_VITALS", "vital_signs", 3, "BP_SYS,BP_DIA", 2),
         ("ivanova.doc", "CREATE_PRESCRIPTION", "prescriptions", 10, "Цефуроксим 500 мг", 26),
         ("alexey", "SET_THRESHOLD", "medical_thresholds", 1, "PULSE", 60)]
w("INSERT INTO audit_log(user_id, action, entity, entity_id, details, ip_address, created_at) VALUES " + ", ".join(
    f"({uid(u)}, '{a}', '{e}', {i if i else 'NULL'}, {q(dt)}, '192.168.1.{10 + k}', {ago(60 * 24 * d + 37 * k)})"
    for k, (u, a, e, i, dt, d) in enumerate(AUDIT)) + ";")

# ------------------------------------------------------------ помощник анализирует данные семьи
w("SELECT assistant_tick();")
w("UPDATE assistant_insights SET created_at = LOCALTIMESTAMP(0) - (id % 7 + 1) * interval '23 minutes' WHERE status = 'NEW';")
print("\n".join(out))
