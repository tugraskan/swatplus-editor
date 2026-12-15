"""Manure databases (manure_om.frt, manure_db.frt) and the graze.ops link to them.

SWAT+ looks up the graze.ops fert name in manure_db.frt (mgt_read_grazeops.f90), and
manure_db.frt names an org_min record in manure_om.frt (manure_db_read.f90). Older
Editor databases stored graze.ops fert as a fertilizer_frt record; this module adds the
manure tables and repoints graze_ops.fert_id to manure_db_frt, keeping graze IDs.
"""

from contextlib import closing
from pathlib import Path
import sqlite3

OM_TABLE = 'manure_om_frt'
DB_TABLE = 'manure_db_frt'
OM_COLUMNS = ('name', 'frac_water', 'fcbn', 'fminn', 'fminp', 'forgn', 'forgp', 'fnh3n', 'description')
DB_COLUMNS = ('name', 'org_min', 'pests', 'paths', 'hmets', 'salts', 'constit', 'description')

DDL = {
	OM_TABLE: [
		'CREATE TABLE "manure_om_frt" ("id" INTEGER NOT NULL PRIMARY KEY, "name" VARCHAR(255) NOT NULL, '
		'"frac_water" REAL NOT NULL, "fcbn" REAL NOT NULL, "fminn" REAL NOT NULL, "fminp" REAL NOT NULL, '
		'"forgn" REAL NOT NULL, "forgp" REAL NOT NULL, "fnh3n" REAL NOT NULL, "description" TEXT)',
		'CREATE UNIQUE INDEX "manure_om_frt_name" ON "manure_om_frt" ("name")',
	],
	DB_TABLE: [
		'CREATE TABLE "manure_db_frt" ("id" INTEGER NOT NULL PRIMARY KEY, "name" VARCHAR(255) NOT NULL, '
		'"org_min" VARCHAR(255) NOT NULL, "pests" VARCHAR(255), "paths" VARCHAR(255), "hmets" VARCHAR(255), '
		'"salts" VARCHAR(255), "constit" VARCHAR(255), "description" TEXT)',
		'CREATE UNIQUE INDEX "manure_db_frt_name" ON "manure_db_frt" ("name")',
	],
}

GRAZE_DDL = [
	'CREATE TABLE "graze_ops" ("id" INTEGER NOT NULL PRIMARY KEY, "name" VARCHAR(255) NOT NULL, "fert_id" INTEGER, '
	'"bm_eat" REAL NOT NULL, "bm_tramp" REAL NOT NULL, "man_amt" REAL NOT NULL, "grz_bm_min" REAL NOT NULL, '
	'"description" TEXT, FOREIGN KEY ("fert_id") REFERENCES "manure_db_frt" ("id") ON DELETE SET NULL)',
	'CREATE UNIQUE INDEX "graze_ops_name" ON "graze_ops" ("name")',
	'CREATE INDEX "graze_ops_fert_id" ON "graze_ops" ("fert_id")',
]

# Fertilizer records the old Editor defaults used for grazing manure -> the manure_db.frt
# records the authoritative reference graze.ops uses for the same animals.
GRAZE_MANURE = {
	'dairy_fr': 'mw_da_sd',
	'beef_fr': 'mw_bf_sd',
	'swine_fr': 'mw_sw_sd',
	'sheep_fr': 'us_sh_sd',
	'goat_fr': 'us_gt_sd',
	'horse_fr': 'us_hr_sd',
}


def tables(connection):
	return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def graze_uses_fertilizer(connection):
	return any(row[2] == 'fertilizer_frt' for row in connection.execute('PRAGMA foreign_key_list(graze_ops)'))


def create_tables(connection):
	existing = tables(connection)
	for table, statements in DDL.items():
		if table not in existing:
			for statement in statements:
				connection.execute(statement)


def copy_reference(connection, reference_db):
	"""Fill empty manure tables from a reference (datasets) database that has them, keeping IDs."""
	if reference_db is None or not Path(reference_db).is_file():
		return
	if connection.execute(f'SELECT COUNT(*) FROM {DB_TABLE}').fetchone()[0] > 0:
		return
	with closing(sqlite3.connect(Path(reference_db).resolve().as_uri() + '?mode=ro', uri=True)) as source:
		if not {OM_TABLE, DB_TABLE} <= tables(source):
			return
		for table, columns in ((OM_TABLE, OM_COLUMNS), (DB_TABLE, DB_COLUMNS)):
			if connection.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0] > 0:
				continue
			names = ', '.join(('id', *columns))
			rows = source.execute(f'SELECT {names} FROM {table} ORDER BY id').fetchall()
			connection.executemany(f'INSERT INTO {table} ({names}) VALUES ({", ".join("?" * (len(columns) + 1))})', rows)


def repoint_graze(connection):
	"""Rebuild graze_ops with fert_id -> manure_db_frt. Returns graze names left without manure."""
	manure = {name: manure_id for manure_id, name in connection.execute(f'SELECT id, name FROM {DB_TABLE}')}
	rows = connection.execute(
		'SELECT g.id, g.name, f.name, g.bm_eat, g.bm_tramp, g.man_amt, g.grz_bm_min, g.description '
		'FROM graze_ops g LEFT JOIN fertilizer_frt f ON f.id = g.fert_id ORDER BY g.id').fetchall()
	unmatched = []
	converted = []
	for graze_id, name, fert_name, *values in rows:
		manure_name = GRAZE_MANURE.get(fert_name, fert_name)
		manure_id = manure.get(manure_name)
		if manure_id is None:
			unmatched.append(name)
		converted.append((graze_id, name, manure_id, *values))
	connection.execute('ALTER TABLE graze_ops RENAME TO graze_ops_fertilizer_old')
	connection.execute('DROP INDEX IF EXISTS graze_ops_name')
	connection.execute('DROP INDEX IF EXISTS graze_ops_fert_id')
	for statement in GRAZE_DDL:
		connection.execute(statement)
	connection.executemany(
		'INSERT INTO graze_ops (id, name, fert_id, bm_eat, bm_tramp, man_amt, grz_bm_min, description) '
		'VALUES (?, ?, ?, ?, ?, ?, ?, ?)', converted)
	connection.execute('DROP TABLE graze_ops_fertilizer_old')
	return unmatched


def ensure(db_file, reference_db=None):
	"""Bring a project or datasets database to the manure layout. Safe to call on every open.

	Returns the graze operations whose old fertilizer has no manure_db.frt record; their
	fert is left empty and graze.ops writes null for them.
	"""
	path = Path(db_file)
	if not path.is_file():
		return []
	with closing(sqlite3.connect(str(path), isolation_level=None)) as connection:
		existing = tables(connection)
		if 'graze_ops' not in existing:
			return []
		needs_graze = 'fertilizer_frt' in existing and graze_uses_fertilizer(connection)
		needs_data = DB_TABLE not in existing or \
			connection.execute(f'SELECT COUNT(*) FROM {DB_TABLE}').fetchone()[0] == 0
		if not needs_graze and not (needs_data and reference_db):
			return []
		connection.execute('BEGIN IMMEDIATE')
		try:
			create_tables(connection)
			copy_reference(connection, reference_db)
			has_manure = connection.execute(f'SELECT COUNT(*) FROM {DB_TABLE}').fetchone()[0] > 0
			# Without manure records the old fertilizer links are kept until a reference database supplies them.
			unmatched = repoint_graze(connection) if has_manure and graze_uses_fertilizer(connection) else []
			connection.execute('COMMIT')
		except Exception:
			connection.execute('ROLLBACK')
			raise
		return unmatched


def project_reference(db_file):
	"""The datasets database a project names in project_config.reference_db, if it exists."""
	with closing(sqlite3.connect(Path(db_file).resolve().as_uri() + '?mode=ro', uri=True)) as connection:
		if 'project_config' not in tables(connection):
			return None
		row = connection.execute('SELECT reference_db FROM project_config LIMIT 1').fetchone()
	if not row or not row[0]:
		return None
	reference = Path(row[0])
	if not reference.is_absolute():
		reference = Path(db_file).resolve().parent / reference
	return str(reference) if reference.is_file() else None
