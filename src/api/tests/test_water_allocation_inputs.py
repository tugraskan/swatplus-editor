from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from database.project import base, config, water_rights
from fileio.config import File_cio


class WaterAllocationInputTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(base.db.close)
        self.directory = Path(temp.name)
        base.db.init(str(self.directory / "project.sqlite"))
        base.db.create_tables([
            config.File_cio, config.File_cio_classification, config.Project_config,
            water_rights.Water_allocation_wro,
        ])
        self.group = config.File_cio_classification.create(name="water_rights")
        config.File_cio.create(classification=self.group, file_name="water_allocation.wro", order_in_class=1)
        self.file = self.directory / "file.cio"

    def test_no_water_allocation_writes_two_nulls(self):
        writer = File_cio(self.file)
        with patch.object(writer, "get_classifications", return_value={}):
            writer.write()
        self.assertEqual(self.file.read_text().splitlines()[1].split(), ["water_rights", "null", "null"])

    def test_includes_the_prepared_pair_without_rewriting_it(self):
        config.File_cio.ensure_water_allocation_inputs()
        config.File_cio.ensure_water_allocation_inputs()
        self.assertEqual(config.File_cio.select().count(), 3)
        contents = {}
        for name in config.WATER_ALLOCATION_INPUTS:
            contents[name] = f"{name} test title\n0\nheader\n"
            (self.directory / name).write_text(contents[name])
        writer = File_cio(self.file, custom_files=config.WATER_ALLOCATION_INPUTS)
        with patch.object(writer, "get_classifications", return_value={}):
            writer.write()
        self.assertEqual(self.file.read_text().splitlines()[1].split(),
                         ["water_rights", *config.WATER_ALLOCATION_INPUTS])
        for name, text in contents.items():
            self.assertEqual((self.directory / name).read_text(), text)

    def test_missing_or_partial_pair_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "requires both"):
            File_cio(self.file, custom_files=config.WATER_ALLOCATION_INPUTS[:1]).write()
        with self.assertRaisesRegex(ValueError, "nonempty place_of_use"):
            File_cio(self.file, custom_files=config.WATER_ALLOCATION_INPUTS).write()
        self.assertFalse(self.file.exists())

    def test_existing_allocation_requires_a_decision(self):
        saved = water_rights.Water_allocation_wro.create(name="previous", rule_typ="test", cha_ob=False)
        with self.assertRaisesRegex(ValueError, "has saved water allocation settings"):
            File_cio(self.file).write()
        writer = File_cio(self.file, ignored_files=config.WATER_ALLOCATION_INPUTS)
        with patch.object(writer, "get_classifications", return_value={}):
            writer.write()
        self.assertEqual(self.file.read_text().splitlines()[1].split(), ["water_rights", "null", "null"])
        self.assertTrue(water_rights.Water_allocation_wro.select().where(water_rights.Water_allocation_wro.id == saved.id).exists())
