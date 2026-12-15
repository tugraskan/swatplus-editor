from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest

from database import manure_layout
from database.project import base, hru_parm_db, ops
from database.project.setup import SetupProjectDatabase
from fileio import hru_parm_db as parm_io, ops as ops_io

DATASETS = Path(__file__).resolve().parents[3] / 'release' / 'build' / 'swatplus_datasets.sqlite'


def data_rows(path):
    """Rows of a SWAT+ text file after its title and header lines, split into fields."""
    return [line.split() for line in Path(path).read_text().splitlines()[2:] if line.strip()]


class ManureInputsTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.addCleanup(SetupProjectDatabase.close)
        self.root = Path(scratch.name)
        self.db_file = self.root / 'project.sqlite'
        self.make_old_project()

    def make_old_project(self):
        """A project as older Editors left it: graze_ops.fert_id -> fertilizer_frt, no manure tables."""
        with closing(sqlite3.connect(self.db_file)) as connection, connection:
            connection.executescript('''
                CREATE TABLE fertilizer_frt (id INTEGER NOT NULL PRIMARY KEY, name VARCHAR(255) NOT NULL,
                    min_n REAL NOT NULL, min_p REAL NOT NULL, org_n REAL NOT NULL, org_p REAL NOT NULL,
                    nh3_n REAL NOT NULL, pathogens VARCHAR(255), description TEXT);
                CREATE TABLE graze_ops (id INTEGER NOT NULL PRIMARY KEY, name VARCHAR(255) NOT NULL,
                    fert_id INTEGER NOT NULL, bm_eat REAL NOT NULL, bm_tramp REAL NOT NULL, man_amt REAL NOT NULL,
                    grz_bm_min REAL NOT NULL, description TEXT,
                    FOREIGN KEY (fert_id) REFERENCES fertilizer_frt (id) ON DELETE CASCADE);
                CREATE TABLE project_config (id INTEGER NOT NULL PRIMARY KEY, reference_db VARCHAR(255));
            ''')
            connection.executemany('INSERT INTO fertilizer_frt VALUES (?, ?, 0, 0, 0, 0, 0, NULL, NULL)',
                                   [(1, 'elem_n'), (2, 'dairy_fr'), (3, 'horse_fr'), (4, 'custom_fr')])
            connection.executemany('INSERT INTO graze_ops VALUES (?, ?, ?, 25, 10, 0.95, 3000, NULL)',
                                   [(7, 'dairy_high', 2), (8, 'horses_low', 3), (9, 'my_graze', 4)])
            connection.execute('INSERT INTO project_config VALUES (1, ?)', (str(DATASETS),))

    def test_old_project_is_repointed_to_manure_on_open(self):
        SetupProjectDatabase.init(str(self.db_file))
        graze = {g.name: (g.id, g.fert.name if g.fert else None) for g in ops.Graze_ops.select()}
        self.assertEqual(graze, {'dairy_high': (7, 'mw_da_sd'), 'horses_low': (8, 'us_hr_sd'), 'my_graze': (9, None)})
        self.assertEqual(hru_parm_db.Manure_db_frt.select().count(), 115)
        self.assertEqual(hru_parm_db.Manure_om_frt.select().count(), 115)
        # A second open changes nothing.
        SetupProjectDatabase.close()
        self.assertEqual(manure_layout.ensure(self.db_file, str(DATASETS)), [])

        output = self.root / 'graze.ops'
        ops_io.Graze_ops(str(output), 'test', 'test').write()
        self.assertEqual([row[:2] for row in data_rows(output)],
                         [['dairy_high', 'mw_da_sd'], ['horses_low', 'us_hr_sd'], ['my_graze', 'null']])

    def test_manure_files_match_the_reference_layout(self):
        SetupProjectDatabase.init(str(self.db_file))
        om, mdb = self.root / 'manure_om.frt', self.root / 'manure_db.frt'
        parm_io.Manure_om_frt(str(om), 'test', 'test').write()
        parm_io.Manure_db_frt(str(mdb), 'test', 'test').write()

        self.assertEqual(Path(om).read_text().splitlines()[1].split(),
                         ['name', 'frac_water', 'fcbn', 'fminn', 'fminp', 'forgn', 'forgp', 'fnh3n', 'description'])
        self.assertEqual(Path(mdb).read_text().splitlines()[1].split(),
                         ['name', 'org_min', 'pests', 'paths', 'hmets', 'salts', 'constit', 'description'])
        om_rows, db_rows = data_rows(om), data_rows(mdb)
        self.assertTrue(all(len(row) == 9 for row in om_rows))
        self.assertTrue(all(len(row) == 8 for row in db_rows))
        self.assertFalse([row[0] for row in db_rows if row[0].endswith('_')])
        om_names = {row[0] for row in om_rows}
        self.assertTrue(all(row[1] in om_names for row in db_rows))
        self.assertIn(['np_bf_lq', 'np_bf_lq', 'null', 'null', 'null', 'null', 'null'], [row[:7] for row in db_rows])


if __name__ == '__main__':
    unittest.main()
