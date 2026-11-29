-- =====================================================================
--  008. Пересмотр ролевой модели и регистрации:
--       вход по логину или e-mail, заявки на регистрацию, статус приглашения
-- =====================================================================

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS is_approved    BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS invite_pending BOOLEAN NOT NULL DEFAULT FALSE;

-- Вход возможен как по username, так и по e-mail (без учета регистра);
-- учетная запись должна быть одобрена главой семьи и активна.
CREATE OR REPLACE FUNCTION check_password(p_username VARCHAR, p_password VARCHAR)
RETURNS TABLE (id INT, username VARCHAR, role user_role) AS $$
    SELECT u.id, u.username, u.role
      FROM users u
     WHERE (u.username = btrim(p_username) OR lower(u.email) = lower(btrim(p_username)))
       AND u.is_active
       AND u.is_approved
       AND (u.locked_until IS NULL OR u.locked_until < now())
       AND u.password_hash = crypt(p_password, u.password_hash);
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION register_failed_login(p_username VARCHAR)
RETURNS TIMESTAMP AS $$
    UPDATE users
       SET failed_logins = CASE WHEN failed_logins + 1 >= 5 THEN 0 ELSE failed_logins + 1 END,
           locked_until  = CASE WHEN failed_logins + 1 >= 5
                                THEN now() + interval '15 minutes' ELSE locked_until END
     WHERE (username = btrim(p_username) OR lower(email) = lower(btrim(p_username)))
       AND is_approved
       AND (locked_until IS NULL OR locked_until < now())
    RETURNING locked_until;
$$ LANGUAGE sql;
