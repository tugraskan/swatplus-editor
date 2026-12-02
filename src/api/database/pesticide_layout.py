"""Add the release's pesticide settings to existing project databases."""

TABLE = 'pesticide_pst'
DEFAULTS = {'harvest_sink': 1.0, 'resistance_n': 1.0}


def existing_columns(database):
    return {column.name for column in database.get_columns(TABLE)}


def ensure_columns(database):
    columns = existing_columns(database)
    if not columns or DEFAULTS.keys() <= columns:
        return

    with database.atomic('IMMEDIATE'):
        columns = existing_columns(database)
        for name, default in DEFAULTS.items():
            if name not in columns:
                database.execute_sql(f'ALTER TABLE {TABLE} ADD COLUMN {name} REAL NOT NULL DEFAULT {default}')
