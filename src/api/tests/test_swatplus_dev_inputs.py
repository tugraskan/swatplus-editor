from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from database.project import base, change, simulation
from fileio import simulation as simulation_io
from fileio.gwflow import Gwflow_files


class SwatplusDevInputsTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(base.db.close)
        self.root = Path(temp.name)
        base.db.init(str(self.root / "project.sqlite"))
        base.db.create_tables([
            simulation.Print_prt, simulation.Print_prt_aa_int, simulation.Print_prt_object,
            change.Cal_parms_cal, change.Calibration_cal,
        ])

    def test_gwflow_cell_is_added_once_and_always_written(self):
        simulation.Print_prt_object.ensure_gwflow_cell()  # no print.prt yet: nothing to attach to
        self.assertEqual(simulation.Print_prt_object.select().count(), 0)

        simulation.Print_prt.create(
            nyskip=1, day_start=0, yrc_start=0, day_end=0, yrc_end=0, interval=1,
            csvout=True, dbout=False, cdfout=False, crop_yld="b", mgtout=False, hydcon=False, fdcout=False)
        simulation.Print_prt_object.ensure_gwflow_cell()
        simulation.Print_prt_object.ensure_gwflow_cell()
        cell = simulation.Print_prt_object.get(simulation.Print_prt_object.name == "gwflow_cell")
        self.assertEqual(simulation.Print_prt_object.select().count(), 1)
        self.assertFalse(any((cell.daily, cell.monthly, cell.yearly, cell.avann)))

        output = self.root / "print.prt"
        simulation_io.Print_prt(str(output), "test", "test").write()
        written = [line.split() for line in output.read_text().splitlines() if line.startswith("gwflow_cell")]
        self.assertEqual(written, [["gwflow_cell", "n", "n", "n", "n"]])

        cell.monthly = True
        cell.save()
        simulation_io.Print_prt(str(output), "test", "test").write()
        written = [line.split() for line in output.read_text().splitlines() if line.startswith("gwflow_cell")]
        self.assertEqual(written, [["gwflow_cell", "n", "y", "n", "n"]])

    def test_cal_parms_use_the_names_swatplus_accepts(self):
        usle_c = change.Cal_parms_cal.create(name="usle_c", obj_typ="plt", abs_min=0.001, abs_max=1.95)
        bank_exp = change.Cal_parms_cal.create(name="bank_exp", obj_typ="rte", abs_min=1.5, abs_max=6)
        change.Calibration_cal.create(cal_parm=bank_exp, chg_typ="pctchg", chg_val=5)

        change.Cal_parms_cal.ensure_model_names()
        change.Cal_parms_cal.ensure_model_names()

        names = {p.name: p for p in change.Cal_parms_cal.select()}
        self.assertNotIn("usle_c", names)
        self.assertIn("bank_exp", names, "a calibration still uses bank_exp, so it is kept")
        self.assertEqual((names["lmf_mat"].obj_typ, names["lmf_mat"].abs_min, names["lmf_mat"].abs_max), ("plt", 0, 1))
        self.assertEqual((names["w_yr"].obj_typ, names["w_yr"].abs_min, names["w_yr"].abs_max), ("rte", 0, 0.1))
        self.assertEqual(change.Calibration_cal.select().count(), 1)
        self.assertIsNone(change.Cal_parms_cal.get_or_none(change.Cal_parms_cal.id == usle_c.id))

    def test_gwflow_no_longer_writes_hru_pump_gw(self):
        self.assertFalse(hasattr(Gwflow_files, "write_hru_pump_observe"))
        stale = self.root / "hru_pump.gw"
        stale.write_text("old\n")
        writer = Gwflow_files.__new__(Gwflow_files)
        writer.file_name = str(self.root)
        writer._remove_if_exists("hru_pump.gw")
        self.assertFalse(stale.exists())


if __name__ == "__main__":
    unittest.main()
