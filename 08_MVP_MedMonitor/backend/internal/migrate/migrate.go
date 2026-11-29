// Package migrate применяет SQL-миграции из каталога db/ с учетом версий
// (таблица schema_migrations). Каждая миграция выполняется в отдельной
// транзакции; демонстрационные данные (*_seed.sql) загружаются по флагу.
package migrate

import (
	"context"
	"database/sql"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

// Run применяет непримененные миграции и возвращает их имена.
func Run(ctx context.Context, db *sql.DB, dir string, withSeed bool) ([]string, error) {
	if _, err := db.ExecContext(ctx, `CREATE TABLE IF NOT EXISTS schema_migrations (
		version    VARCHAR(100) PRIMARY KEY,
		applied_at TIMESTAMP    NOT NULL DEFAULT now())`); err != nil {
		return nil, err
	}
	// одновременно миграции применяет только один экземпляр сервера
	if _, err := db.ExecContext(ctx, `SELECT pg_advisory_lock(727001)`); err != nil {
		return nil, err
	}
	defer db.ExecContext(context.Background(), `SELECT pg_advisory_unlock(727001)`)

	files, err := filepath.Glob(filepath.Join(dir, "*.sql"))
	if err != nil {
		return nil, err
	}
	sort.Strings(files)
	applied := map[string]bool{}
	rows, err := db.QueryContext(ctx, `SELECT version FROM schema_migrations`)
	if err != nil {
		return nil, err
	}
	for rows.Next() {
		var v string
		rows.Scan(&v)
		applied[v] = true
	}
	rows.Close()

	// база создана ранее без журнала миграций (скриптом psql): базовая линия
	if len(applied) == 0 {
		var exists bool
		db.QueryRowContext(ctx, `SELECT to_regclass('public.users') IS NOT NULL`).Scan(&exists)
		if exists {
			for _, f := range files {
				name := filepath.Base(f)
				if name >= "004" {
					break
				}
				applied[name] = true
				db.ExecContext(ctx, `INSERT INTO schema_migrations(version) VALUES ($1)`, name)
			}
			// демонстрационные данные могли быть загружены вручную
			var users int
			db.QueryRowContext(ctx, `SELECT count(*) FROM users`).Scan(&users)
			if users > 0 {
				applied["003_seed.sql"] = true
				db.ExecContext(ctx, `INSERT INTO schema_migrations(version) VALUES ('003_seed.sql')`)
			}
			// 004 могла быть применена вручную
			var has bool
			db.QueryRowContext(ctx, `SELECT to_regclass('public.auth_sessions') IS NOT NULL`).Scan(&has)
			if has {
				applied["004_extensions.sql"] = true
				db.ExecContext(ctx, `INSERT INTO schema_migrations(version) VALUES ('004_extensions.sql')`)
			}
		}
	}

	var done []string
	for _, f := range files {
		name := filepath.Base(f)
		if applied[name] {
			continue
		}
		if strings.Contains(name, "seed") {
			if !withSeed {
				continue
			}
			// демонстрационные данные загружаются один раз: если база уже
			// заполнена прежней версией (003_seed.sql), новая не применяется
			if prev := seedApplied(applied); prev != "" {
				log.Printf("миграция %s пропущена: демонстрационные данные уже загружены (%s)", name, prev)
				continue
			}
		}
		body, err := os.ReadFile(f)
		if err != nil {
			return done, err
		}
		tx, err := db.BeginTx(ctx, nil)
		if err != nil {
			return done, err
		}
		if _, err := tx.ExecContext(ctx, string(body)); err != nil {
			tx.Rollback()
			return done, fmt.Errorf("миграция %s: %w", name, err)
		}
		if _, err := tx.ExecContext(ctx, `INSERT INTO schema_migrations(version) VALUES ($1)`, name); err != nil {
			tx.Rollback()
			return done, err
		}
		if err := tx.Commit(); err != nil {
			return done, err
		}
		log.Printf("миграция применена: %s", name)
		done = append(done, name)
	}
	return done, nil
}

func seedApplied(applied map[string]bool) string {
	for v := range applied {
		if strings.Contains(v, "seed") {
			return v
		}
	}
	return ""
}
