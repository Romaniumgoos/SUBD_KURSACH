-- =====================================================================
--  009. Мультисемейность: таблица families с кодом присоединения (invite_code)
--       и привязка users / patients к семье (family_id)
-- =====================================================================

CREATE TABLE IF NOT EXISTS families (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(120) NOT NULL,
    invite_code VARCHAR(20)  NOT NULL UNIQUE,
    created_at  TIMESTAMP    NOT NULL DEFAULT LOCALTIMESTAMP(0)
);

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS family_id INT REFERENCES families(id) ON DELETE CASCADE;

ALTER TABLE patients
    ADD COLUMN IF NOT EXISTS family_id INT REFERENCES families(id) ON DELETE CASCADE;

CREATE INDEX IF NOT EXISTS ix_users_family    ON users(family_id);
CREATE INDEX IF NOT EXISTS ix_patients_family ON patients(family_id);

-- Для уже существующей демонстрационной семьи создаем запись № 1 с кодом ROGAL-2026
INSERT INTO families(id, name, invite_code)
SELECT 1, 'Семья Рогаль', 'ROGAL-2026'
WHERE EXISTS (SELECT 1 FROM users)
ON CONFLICT (id) DO NOTHING;

SELECT setval(
    pg_get_serial_sequence('families', 'id'),
    COALESCE((SELECT max(id) FROM families), 1),
    EXISTS (SELECT 1 FROM families)
);

UPDATE users    SET family_id = 1 WHERE family_id IS NULL AND EXISTS (SELECT 1 FROM families WHERE id = 1);
UPDATE patients SET family_id = 1 WHERE family_id IS NULL AND EXISTS (SELECT 1 FROM families WHERE id = 1);
