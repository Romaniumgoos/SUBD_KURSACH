-- =====================================================================
--  011. Учетная запись глобального администратора системы (sysadmin)
-- =====================================================================

INSERT INTO users(username, password_hash, email, phone, role, is_active, is_approved, invite_pending, family_id)
VALUES ('sysadmin', crypt('Passw0rd!', gen_salt('bf', 8)), 'sysadmin@medmon.by', NULL, 'SUPERADMIN', TRUE, TRUE, FALSE, NULL)
ON CONFLICT (username) DO NOTHING;
