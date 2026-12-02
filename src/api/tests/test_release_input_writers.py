from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from actions.import_export_data import ImportExportData
from database.project import base, change, channel, hru, hru_parm_db, hydrology
from database.project.setup import SetupProjectDatabase
from fileio.base import write_csv
from fileio import change as change_io, channel as channel_io, hru as hru_io, hru_parm_db as parm_io


class ReleaseInputWritersTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.addCleanup(SetupProjectDatabase.close)
        self.root = Path(scratch.name)
        self.db_file = self.root / "project.sqlite"
        SetupProjectDatabase.init(str(self.db_file))
        base.db.create_tables([
            change.Plant_gro_sft, change.Plant_gro_sft_item, channel.Hyd_sed_lte_cha,
            hru.Hru_data_hru, hydrology.Field_fld, hru_parm_db.Pathogens_pth,
            hru_parm_db.Pesticide_pst,
        ])

    def test_hru_writes_the_selected_field_name(self):
        field = hydrology.Field_fld.create(name="field_a", len=10, wd=5, ang=0)
        hru.Hru_data_hru.create(name="hru_with_field", field=field)
        hru.Hru_data_hru.create(name="hru_without_field")
        output = self.root / "hru-data.hru"
        hru_io.Hru_data_hru(output).write()
        rows = output.read_text().splitlines()[2:]
        self.assertEqual([row.split()[-1] for row in rows], ["field_a", "null"])

    def test_blank_channel_order_writes_integer_zero(self):
        table = channel.Hyd_sed_lte_cha
        values = {field.name: 1.0 for field in table._meta.sorted_fields if field.field_type == "DOUBLE"}
        row = table.create(name="channel_a", order=None, **values)
        table.create(name="channel_b", order=" 3 ", **values)
        output = self.root / "hyd-sed-lte.cha"
        writer = channel_io.Hyd_sed_lte_cha(output)
        writer.write()
        self.assertEqual([line.split()[1] for line in output.read_text().splitlines()[2:]], ["0", "3"])
        row.order = "4.2"
        row.save()
        with self.assertRaisesRegex(ValueError, "channel_a: channel order must be a whole number"):
            writer.write()

    def test_pathogen_minimum_concentration_round_trips(self):
        table = hru_parm_db.Pathogens_pth
        values = {field.name: 1.0 for field in table._meta.sorted_fields if field.field_type == "DOUBLE"}
        table.create(**{**values, "name": "test", "swf": 0.25, "conc_min": 30.0})
        output = self.root / "pathogens.pth"
        writer = parm_io.Pathogens_pth(output)
        writer.write()
        _, header, row = output.read_text().splitlines()
        self.assertEqual(len(row.split()), 18)
        self.assertNotIn("swf", header.split())
        self.assertEqual(float(row.split()[-1]), 30)
        table.delete().execute()
        writer.read()
        saved = table.get()
        self.assertEqual((saved.swf, saved.conc_min), (0.0, 30.0))

    def test_existing_pesticide_rows_get_release_defaults(self):
        table = hru_parm_db.Pesticide_pst
        values = {field.name: 1.0 for field in table._meta.sorted_fields if field.field_type == "DOUBLE"}
        row = table.create(name="test", description="grower's example", **values)
        base.db.execute_sql("ALTER TABLE pesticide_pst DROP COLUMN harvest_sink")
        base.db.execute_sql("ALTER TABLE pesticide_pst DROP COLUMN resistance_n")
        SetupProjectDatabase.close()
        SetupProjectDatabase.init(str(self.db_file))
        updated = table.get_by_id(row.id)
        self.assertEqual((updated.harvest_sink, updated.resistance_n), (1.0, 1.0))
        updated.resistance_n = 0.75
        updated.harvest_sink = 0.0
        updated.save()
        output = self.root / "pesticide.pes"
        writer = parm_io.Pesticide_pst(output)
        writer.write()
        _, header, line = output.read_text().splitlines()
        self.assertEqual(header.split()[-3:], ["harvest_sink", "resistance_n", "description"])
        self.assertTrue(line.endswith("0.75000  'grower''s example'"), line)
        table.delete().execute()
        writer.read()
        saved = table.get()
        self.assertEqual((saved.harvest_sink, saved.resistance_n), (0.0, 0.75))
        self.assertEqual(saved.description, "grower's example")
        saved.description = None
        saved.save()
        writer.write()
        self.assertTrue(output.read_text().splitlines()[2].endswith("''"))

    def test_pesticide_csv_from_existing_editor_keeps_saved_settings(self):
        table = hru_parm_db.Pesticide_pst
        values = {field.name: 0.5 for field in table._meta.sorted_fields if field.field_type == "DOUBLE"}
        row = table.create(name="test", description="example", **{**values, "harvest_sink": 0})
        output = self.root / "pesticides.csv"
        write_csv(output, table, True, ignored_cols=["harvest_sink", "resistance_n"])
        table.update(description="stale").where(table.id == row.id).execute()
        ImportExportData(str(output), "pest", str(self.db_file)).import_csv()
        saved = table.get_by_id(row.id)
        self.assertEqual((saved.harvest_sink, saved.resistance_n, saved.description), (0.0, 0.5, "example"))

    def test_plant_growth_writes_region_element_count(self):
        region = change.Plant_gro_sft.create(name="region_a")
        change.Plant_gro_sft_item.create(name="crop_a", plant_gro_sft=region)
        output = self.root / "plant_gro.sft"
        change_io.Plant_gro_sft(output).write()
        lines = output.read_text().splitlines()
        self.assertEqual(lines[2].split(), ["name", "num", "nspu"])
        self.assertEqual(lines[3].split(), ["region_a", "1", "0"])


if __name__ == "__main__":
    unittest.main()
