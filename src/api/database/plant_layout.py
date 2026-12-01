"""Additive storage for fields used by the 58-column SWAT+ plant format."""

from contextlib import closing
from pathlib import Path
import ntpath
import re
import sqlite3

REPLACEMENTS = {27: 'leaf_bm_fr', 49: 'rt_depco', 51: 'rsd_cov', 52: 'bio_cov'}
TAIL = ('avg_lig_frac', 'ab_lig_frac', 'bg_lig_frac', 'class', 'description')
FIELDS = (*REPLACEMENTS.values(), *TAIL[:3], 'plant_class')
# The defaults used by the candidate's Osu_1hru conversion.
DEFAULTS = (0.03, 0.2, 0.75, 0.2, 0.12, 0.12, 0.12, 'none')
LEGACY_FIELDS = ('usle_c_min', 'frac_sw_gro', 'rsd_pctcov', 'rsd_covfac')
REVIEW = 'plant_58_review'
NO_LEGACY = 'plant_58_no_legacy_values'
COLUMNS = {**dict.fromkeys(FIELDS[:7], 'REAL'), 'plant_class': 'TEXT',
           REVIEW: 'INTEGER NOT NULL DEFAULT 0', NO_LEGACY: 'INTEGER NOT NULL DEFAULT 0'}
MISSING = ' OR '.join(f'{column} IS NULL' for column in FIELDS)
ASSIGN_FIELDS = ', '.join(f'{column} = ?' for column in FIELDS)
SELECT_FIELDS = ', '.join(FIELDS)


def uses_legacy_format(swat_version, swat_executable=None):
    """Keep the old layout for releases through 62.0.1."""
    binary_name = ntpath.basename(swat_executable or '')
    versioned_binary = re.match(r'^swatplus-(\d+\.\d+\.\d+)-(?:ifx|ifo|gnu)-', binary_name, re.IGNORECASE)
    label = versioned_binary.group(1) if versioned_binary else (swat_version or '').strip()
    match = re.fullmatch(r'(?:rev\.\s*)?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:\s+\([^()]+\))?', label, re.IGNORECASE)
    if not match:
        return False
    return tuple(int(part or 0) for part in match.groups()) <= (62, 0, 1)


def columns(connection):
    return {row[1] for row in connection.execute('PRAGMA table_info(plants_plt)')}


def ensure_columns(connection):
    existing = columns(connection)
    if not existing:
        raise ValueError('The database has no plants_plt table.')
    for name, data_type in COLUMNS.items():
        if name not in existing:
            connection.execute(f'ALTER TABLE plants_plt ADD COLUMN {name} {data_type}')


def connect(db_file, read_only=False):
    path = Path(db_file).resolve()
    mode = 'ro' if read_only else 'rw'
    connection = sqlite3.connect(path.as_uri() + '?mode=' + mode, uri=True)
    connection.execute('PRAGMA foreign_keys = ON')
    return connection


def reference_from_database(db_file):
    if db_file is None or not Path(db_file).is_file():
        return {}
    with closing(connect(db_file, read_only=True)) as connection:
        if not set(COLUMNS) <= columns(connection):
            return {}
        rows = connection.execute(
            f'SELECT name, {SELECT_FIELDS} FROM plants_plt WHERE NOT ({MISSING}) AND {REVIEW} = 0')
        return {name.casefold(): tuple(values) for name, *values in rows}


def migrate(db_file, reference):
    """Populate the new fields in place. Preserve ids, legacy fields and saved candidate edits."""
    with closing(connect(db_file)) as connection, connection:
        connection.execute('BEGIN IMMEDIATE')
        ensure_columns(connection)
        pending = connection.execute(f'SELECT id, name, {SELECT_FIELDS} FROM plants_plt WHERE {MISSING}').fetchall()
        if pending and not reference:
            raise ValueError('Use an updated Editor reference database or select a 58-column reference plants.plt to initialize new plant fields.')
        for plant_id, name, *saved in pending:
            matched = reference.get(name.casefold())
            values = tuple(old if old is not None else new
                           for old, new in zip(saved, DEFAULTS if matched is None else matched))
            connection.execute(f'UPDATE plants_plt SET {ASSIGN_FIELDS}, {REVIEW} = ? WHERE id = ?',
                               (*values, int(matched is None), plant_id))


def candidate_rows(db_file, fields):
    with closing(connect(db_file, read_only=True)) as connection:
        if not set(COLUMNS) <= columns(connection):
            raise ValueError('The project has not initialized its 58-column plant fields.')
        connection.row_factory = sqlite3.Row
        rows = connection.execute(f'SELECT {", ".join(fields)}, {REVIEW} FROM plants_plt ORDER BY name').fetchall()
        for row in rows:
            if any(row[field] is None for field in FIELDS):
                raise ValueError(f'Plant {row["name"]} needs its 58-column fields initialized.')
        return rows, [row['name'] for row in rows if row[REVIEW]]


def import_records(db_file, records):
    """Import a validated file without replacing existing rows or losing their references."""
    with closing(connect(db_file)) as connection, connection:
        connection.execute('BEGIN IMMEDIATE')
        ensure_columns(connection)
        by_name = {}
        for plant_id, name in connection.execute('SELECT id, name FROM plants_plt'):
            by_name.setdefault(name.casefold(), []).append(plant_id)
        for record in records:
            name = record['name']
            matches = by_name.get(name.casefold(), [])
            if len(matches) > 1:
                raise ValueError(f'The database has multiple plants matching {name}.')
            if matches:
                # Preserve the stored name, its case and the four legacy values.
                fields = [field for field in record if field != 'name']
                assignments = ', '.join(f'{field} = ?' for field in fields)
                connection.execute(f'UPDATE plants_plt SET {assignments}, {REVIEW} = 0 WHERE id = ?',
                                   (*(record[field] for field in fields), matches[0]))
            else:
                # Old schemas require the legacy columns to be non-null. Protect these rows
                # from being exported to a version that would use the placeholder values.
                values = {**record, **dict.fromkeys(LEGACY_FIELDS, 0), NO_LEGACY: 1}
                fields = ', '.join(values)
                placeholders = ', '.join('?' for _ in values)
                connection.execute(f'INSERT INTO plants_plt ({fields}) VALUES ({placeholders})',
                                   tuple(values.values()))


def check_legacy_export(db_file):
    with closing(connect(db_file, read_only=True)) as connection:
        if NO_LEGACY not in columns(connection):
            return
        names = [row[0] for row in connection.execute(
            f'SELECT name FROM plants_plt WHERE {NO_LEGACY} = 1 ORDER BY name')]
    if names:
        raise ValueError('These plants only have 58-column values. Select the release-candidate plant export: '
                         + ', '.join(names))
