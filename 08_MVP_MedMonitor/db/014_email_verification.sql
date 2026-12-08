-- =====================================================================
--  014. Подтверждение e-mail по 6-значному коду при регистрации
-- =====================================================================

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT TRUE;

CREATE TABLE IF NOT EXISTS email_verifications (
    id          SERIAL      PRIMARY KEY,
    user_id     INTEGER     NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    code_hash   CHAR(64)    NOT NULL,
    attempts    SMALLINT    NOT NULL DEFAULT 0,
    created_at  TIMESTAMP   NOT NULL DEFAULT now(),
    expires_at  TIMESTAMP   NOT NULL,
    used_at     TIMESTAMP,
    CHECK (expires_at > created_at)
);
CREATE INDEX IF NOT EXISTS ix_email_verif_user ON email_verifications(user_id) WHERE used_at IS NULL;
