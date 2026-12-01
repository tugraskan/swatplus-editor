from contextlib import closing
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from actions.write_files import WriteFiles
from database import lib, plant_layout
from database.project import base, basin, config, init, lum
from database.project.hru_parm_db import Plants_plt as Plant
from fileio.hru_parm_db import Plants_plt
from helpers import swat_version


class PlantLayoutTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / 'project.sqlite'
        self.reference = self.root / 'reference.sqlite'
        self.make_reference_database()

        base.db.init(str(self.project), pragmas={'foreign_keys': 1})
        self.addCleanup(base.db.close)
        base.db.create_tables([Plant, init.Plant_ini, init.Plant_ini_item, lum.Management_sch,
                               lum.Management_sch_op, config.Project_config, config.File_cio,
                               config.File_cio_classification, basin.Codes_bsn])
        self.standard = Plant.create(**self.legacy_plant('corn', 'Calibrated field crop', 87.5))
        self.custom = Plant.create(**self.legacy_plant('custom', 'Local crop', 63.0))
        community = init.Plant_ini.create(name='community', rot_yr_ini=1)
        self.community_item = init.Plant_ini_item.create(
            plant_ini=community, plnt_name=self.standard, lc_status=True, lai_init=0, bm_init=0,
            phu_init=0, plnt_pop=0, yrs_init=0, rsd_init=0)
        schedule = lum.Management_sch.create(name='schedule')
        self.schedule_op = lum.Management_sch_op.create(
            management_sch=schedule, op_typ='plnt', mon=5, day=1, hu_sch=0,
            op_data1='custom', op_data3=0, order=1)
        config.Project_config.create(input_files_dir='TxtInOut', reference_db=self.reference.name)
        category = config.File_cio_classification.create(name='hru_parm_db')
        for index in range(1, 11):
            config.File_cio.create(classification=category, order_in_class=index,
                                   file_name='plants.plt' if index == 1 else 'null')

    reference_values = (0.22, 0.35, 0.8, 0.19, 0.1, 0.24, 0.27, 'row_crop')

    @staticmethod
    def legacy_plant(name, description, biomass):
        values = {field.name: 0.1 for field in Plant._meta.sorted_fields if field.name != 'id'}
        values.update(name=name, plnt_typ='warm_annual', gro_trig='temp_gro', days_mat=100, yrs_mat=0,
                      description=description, bm_e=biomass)
        return values

    def make_reference_database(self):
        base.db.init(str(self.reference))
        base.db.create_tables([Plant])
        Plant.create(**self.legacy_plant('corn', 'Reference crop', 45.0))
        base.db.close()
        plant_layout.migrate(self.reference, {'corn': self.reference_values})

    def rows(self):
        rows, review = plant_layout.candidate_rows(self.project, Plants_plt.candidate_fields())
        return {row['name']: dict(row) for row in rows}, review

    def export(self, version='plants-58col'):
        writer = WriteFiles(str(self.project), version)
        writer.write_parm_db(0, 1)
        return self.root / 'TxtInOut' / 'plants.plt'

    def write_import(self, records):
        path = self.root / 'import.plt'
        fields = Plants_plt.candidate_fields()
        lines = [' '.join(Plants_plt.format_candidate_field(field, record[field]) for field in fields)
                 for record in records]
        path.write_text('title\n' + ' '.join(Plants_plt.candidate_header()) + '\n' +
                        '\n'.join(lines) + '\n', encoding='utf-8')
        return path

    def test_candidate_export_upgrades_in_place_and_is_idempotent(self):
        output = self.export('rev. 62.1.0')
        first, review = self.rows()
        self.assertEqual(review, ['custom'])
        self.assertEqual(tuple(first['corn'][name] for name in plant_layout.FIELDS), self.reference_values)
        self.assertEqual(tuple(first['custom'][name] for name in plant_layout.FIELDS), plant_layout.DEFAULTS)
        self.assertEqual(first['corn']['bm_e'], 87.5)
        self.assertEqual(first['corn']['description'], 'Calibrated field crop')
        self.assertEqual(init.Plant_ini_item.get_by_id(self.community_item.id).plnt_name_id, self.standard.id)
        self.assertEqual(lum.Management_sch_op.get_by_id(self.schedule_op.id).op_data1, self.custom.name)

        first_output = Plants_plt.read_candidate_records(output)
        # Existing projects can still export after the reference is moved.
        self.reference.rename(self.root / 'moved-reference.sqlite')
        self.assertEqual(Plants_plt.read_candidate_records(self.export(None)), first_output)
        self.assertEqual(self.rows(), (first, review))

    def test_legacy_release_still_gets_54_columns(self):
        legacy = self.export('rev. 62.0.1 (official)')
        self.assertEqual(len(legacy.read_text().splitlines()[1].split()), 54)
        with closing(sqlite3.connect(self.project)) as connection:
            self.assertTrue(set(plant_layout.FIELDS).isdisjoint(plant_layout.columns(connection)))

    def test_release_version_detection(self):
        for label in ('rev. 62', '62.0.0', 'REV. 62.0.1 (gfortran)', '61.2.0'):
            with self.subTest(label=label):
                self.assertTrue(swat_version.is_62_0_1_or_older(label))
        for label in (None, 'plants-58col', '62.0.1-dev', '62.0.2', '62.1.0'):
            with self.subTest(label=label):
                self.assertFalse(swat_version.is_62_0_1_or_older(label))
        self.assertTrue(swat_version.is_62_0_1_or_older(None, r'C:\SWAT\swatplus-62.0.1-ifo-win_amd64-Rel.exe'))
        self.assertFalse(swat_version.is_62_0_1_or_older('rev. 62.0.1', 'swatplus-62.1.0-ifx-lin_x86_64-Rel'))
        self.assertFalse(swat_version.is_62_0_1_or_older(None, 'swatplus-plants-58col-ifx-win_amd64-Rel.exe'))

    def test_import_validates_whole_file_and_keeps_existing_plant_id(self):
        self.export()
        before, _ = self.rows()
        updated = {**before['corn'], 'rt_depco': 0.57, 'description': 'Farmer\'s "trial"/field'}
        new_plant = {**updated, 'name': 'new_crop'}
        path = self.write_import([updated, new_plant])
        with path.open('a', encoding='utf-8') as file:
            file.write('broken 1\n')
        with self.assertRaisesRegex(ValueError, 'expected 58 plant fields'):
            Plants_plt(path).read()
        self.assertEqual(self.rows()[0], before)
        self.assertEqual(Plant.select().count(), 2)

        Plants_plt(self.write_import([updated, new_plant])).read()
        after = self.rows()[0]
        self.assertEqual(after['corn']['description'], updated['description'])
        self.assertEqual(after['new_crop']['rt_depco'], 0.57)
        self.assertEqual(Plant.get(Plant.name == 'corn').id, self.standard.id)
        self.assertEqual(Plant.get(Plant.name == 'corn').frac_sw_gro, 0.1)
        self.assertEqual(init.Plant_ini_item.get_by_id(self.community_item.id).plnt_name_id, self.standard.id)
        exported = {record['name']: record for record in Plants_plt.read_candidate_records(self.export())}
        self.assertEqual(exported['corn']['description'], updated['description'])
        self.assertEqual(exported['corn']['rt_depco'], 0.57)
        with self.assertRaisesRegex(ValueError, 'new_crop'):
            Plants_plt(self.root / 'legacy.plt').write()

    def test_copy_preserves_the_new_fields_for_fresh_projects(self):
        other = self.root / 'new-project.sqlite'
        original = base.db.database
        base.db.close()
        base.db.init(str(other))
        base.db.create_tables([Plant])
        base.db.close()
        base.db.init(original)
        lib.copy_table('plants_plt', self.reference, other)
        self.assertEqual(plant_layout.reference_from_database(other), {'corn': self.reference_values})

    def test_missing_reference_keeps_legacy_database_intact(self):
        with self.assertRaisesRegex(ValueError, 'reference database'):
            plant_layout.migrate(self.project, {})
        with closing(sqlite3.connect(self.project)) as connection:
            self.assertTrue(set(plant_layout.FIELDS).isdisjoint(plant_layout.columns(connection)))
        self.assertEqual(Plant.select().count(), 2)


if __name__ == '__main__':
    unittest.main()
