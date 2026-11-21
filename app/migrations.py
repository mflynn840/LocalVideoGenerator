from sqlalchemy import Engine, inspect, text


def upgrade_database(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
        )
        applied = {
            row[0]
            for row in connection.execute(text("SELECT version FROM schema_migrations")).all()
        }

        if 1 not in applied:
            columns = {column["name"] for column in inspect(connection).get_columns("videos")}
            migrations = {
                "source_prompt": "ALTER TABLE videos ADD COLUMN source_prompt TEXT",
                "prompt_mode": "ALTER TABLE videos ADD COLUMN prompt_mode VARCHAR(20) NOT NULL DEFAULT 'direct'",
                "script_text": "ALTER TABLE videos ADD COLUMN script_text TEXT NOT NULL DEFAULT ''",
            }
            for column, statement in migrations.items():
                if column not in columns:
                    connection.execute(text(statement))
            connection.execute(text("INSERT INTO schema_migrations (version) VALUES (1)"))

        if 2 not in applied:
            columns = {column["name"] for column in inspect(connection).get_columns("videos")}
            if "progress" not in columns:
                connection.execute(
                    text("ALTER TABLE videos ADD COLUMN progress INTEGER NOT NULL DEFAULT 0")
                )
            connection.execute(text("INSERT INTO schema_migrations (version) VALUES (2)"))
