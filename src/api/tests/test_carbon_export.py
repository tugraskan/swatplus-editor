from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from actions.write_files import WriteFiles
from database.project import base, basin, config


class CarbonExportTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(base.db.close)
        self.output = Path(temp.name)
        self.project = self.output / "project.sqlite"
        base.db.init(str(self.project))
        base.db.create_tables([
            basin.Codes_bsn, basin.Carbon_bsn, basin.Carbon_lyr_bsn,
            config.Project_config, config.File_cio_classification, config.File_cio,
        ])
        codes = {
            field.name: "null" if field.field_type in ("VARCHAR", "TEXT") else 0
            for field in basin.Codes_bsn._meta.sorted_fields if field.name != "id"
        }
        codes["carbon"] = 2
        basin.Codes_bsn.create(**codes)
        basin.Carbon_bsn.create(init_seq=0.95, cpr_ref=200.25, mathers_method=1)
        basin.Carbon_lyr_bsn.create(layer=1)
        basin.Carbon_lyr_bsn.create(layer=2, hp_rate=0.00001212)
        config.Project_config.create(input_files_dir=str(self.output))
        classification = config.File_cio_classification.create(name="basin")
        for order, filename in enumerate(("null", "null", "carbon.bsn"), 1):
            config.File_cio.create(classification=classification, order_in_class=order, file_name=filename)

    def export_basin(self, version, **options):
        writer = WriteFiles(str(self.project), version, **options)
        writer.write_basin(0, 3)

    def test_release_carbon_layout_and_layer_precision(self):
        config.File_cio.update(file_name="custom.bsn").where(config.File_cio.order_in_class == 3).execute()
        self.export_basin("62.1.0", plant_format="legacy")
        _, header, values = (self.output / "custom.bsn").read_text().splitlines()
        self.assertEqual(header.split(), (
            "init_litter init_microb init_slow init_passive koc_c solc_ratio till_eff_days "
            "manure_c_frac bio_consol till_consol tmpf_eqn watf_eqn t_cbn_min t_cbn_opt t_cbn_max "
            "bmix_a bmix_b bmix_c tillmix_a tillmix_b tillmix_c sfc_rsd_photodeg "
            "cnr_cap cnr_ref cpr_cap cpr_ref mathers_method cbn_diagnostics"
        ).split())
        self.assertEqual(len(values.split()), 28)
        self.assertEqual(float(values.split()[0]), 0.05)
        self.assertEqual(float(values.split()[-3]), 200.25)
        self.assertEqual(values.split()[-2:], ["1", "0"])
        _, _, first_layer, second_layer = (self.output / "custom_lyr.bsn").read_text().splitlines()
        self.assertEqual(float(first_layer.split()[1]), 0.000012)
        self.assertEqual(float(second_layer.split()[1]), 0.00001212)
        self.assertEqual(basin.Carbon_bsn.get().init_seq, 0.95)

    def test_legacy_carbon_layout(self):
        config.File_cio.update(file_name="custom").where(config.File_cio.order_in_class == 3).execute()
        self.export_basin("62.0.1", plant_format="candidate")
        _, header, values = (self.output / "custom").read_text().splitlines()
        self.assertEqual(header.split()[0], "init_seq")
        self.assertEqual(header.split()[22], "n_act_frac")
        self.assertEqual(header.split()[-1], "mathers_method")
        self.assertEqual(len(values.split()), 28)
        self.assertEqual(float(values.split()[0]), 0.95)
        self.assertTrue((self.output / "custom_lyr.bsn").is_file())

    def test_carbon_disabled_skips_both_files(self):
        basin.Codes_bsn.update(carbon=0).execute()
        self.export_basin("62.1.0")
        self.assertFalse((self.output / "carbon.bsn").exists())
        self.assertFalse((self.output / "carbon_lyr.bsn").exists())


if __name__ == "__main__":
    unittest.main()
