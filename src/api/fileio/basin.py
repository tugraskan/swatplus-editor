from .base import BaseFileModel, FileColumn
from database.project import base as project_base
from database.project import basin as project_basin
from database.datasets import base as datasets_base
from database.datasets import basin as datasets_basin
from database import lib as db_lib

from helpers import utils
import database.project.basin as db


class Codes_bsn(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database='project'):
		"""
		Read a codes.bsn text file into the database.
		:param database: project or datasets
		:return:
		"""
		if database == 'project':
			self.read_default_table(project_basin.Codes_bsn, project_base.db, 24, ignore_id_col=True)
		else:
			self.read_default_table(datasets_basin.Codes_bsn, datasets_base.db, 24, ignore_id_col=True)

	def write(self):
		"""cb = db.Codes_bsn.get_or_none()
		if cb is not None and cb.i_fpwet == 2:
			db.Codes_bsn.update({db.Codes_bsn.i_fpwet: 1}).execute()"""

		self.write_default_table(db.Codes_bsn, True)


class Parameters_bsn(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database='project'):
		"""
		Read a parameters.bsn text file into the database.
		:param database: project or datasets
		:return:
		"""
		if database == 'project':
			self.read_default_table(project_basin.Parameters_bsn, project_base.db, 43, ignore_id_col=True)
		else:
			self.read_default_table(datasets_basin.Parameters_bsn, datasets_base.db, 43, ignore_id_col=True)

	def write(self):
		self.write_default_table(db.Parameters_bsn, True, value_overrides={'lin_sed': '0.0', 'exp_sed': '0.0'}, precision_overrides={'day_lag_max': 0})


class Carbon_bsn(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self):
		pass

	def write(self, use_62_0_1_layout=False):
		codes_bsn = db.Codes_bsn.get_or_none()
		if codes_bsn is None or codes_bsn.carbon != 2:
			return
		if use_62_0_1_layout:
			self.write_default_table(db.Carbon_bsn, True)
			return

		table = db.Carbon_bsn
		# The project stores the sequestered fraction. The model reads its complement.
		init_litter = (1 - table.init_seq).alias('init_litter')
		fields = [
			table.init_microb, table.init_slow, table.init_passive, table.koc_c,
			table.solc_ratio, table.till_eff_days, table.manure_c_frac, table.bio_consol,
			table.till_consol, table.tmpf_eqn, table.watf_eqn, table.t_cbn_min,
			table.t_cbn_opt, table.t_cbn_max, table.bmix_a, table.bmix_b, table.bmix_c,
			table.tillmix_a, table.tillmix_b, table.tillmix_c, table.sfc_rsd_photodeg,
			table.cnr_cap, table.cnr_ref, table.cpr_cap, table.cpr_ref, table.mathers_method,
		]
		columns = [FileColumn(table.init_seq, query_alias='init_litter', precision_override=10)]
		columns.extend(FileColumn(field, precision_override=10) for field in fields)
		# The Editor has no setting for the model's historical carbon diagnostics.
		columns.append(FileColumn('cbn_diagnostics', not_in_db=True, value_override=0))
		self.write_query(table.select(init_litter, *fields).order_by(table.id), columns)


class Carbon_lyr_bsn(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self):
		pass

	def write(self):
		codes_bsn = db.Codes_bsn.get_or_none()
		if codes_bsn is not None and codes_bsn.carbon == 2:
			precision = {
				field.name: 10 for field in db.Carbon_lyr_bsn._meta.sorted_fields
				if field.name not in ('id', 'layer')
			}
			self.write_default_table(db.Carbon_lyr_bsn, True, precision_overrides=precision)
