import math

from .base import BaseFileModel
from database.project import base as project_base
from database.project import hru_parm_db as project_parmdb
from database.datasets import base as datasets_base
from database.datasets import hru_parm_db as datasets_parmdb
from database import lib as db_lib

from helpers import utils
import database.project.hru_parm_db as db


class Plants_plt(BaseFileModel):
	# The candidate reuses four positions for different parameters.
	candidate_columns = {27: 'leaf_bm_fr', 49: 'rt_depco', 51: 'rsd_cov', 52: 'bio_cov'}
	candidate_tail = ('avg_lig_frac', 'ab_lig_frac', 'bg_lig_frac', 'class', 'description')
	# The fallback values follow the candidate's conversion of Osu_1hru.
	candidate_defaults = (0.03, 0.2, 0.75, 0.2, 0.12, 0.12, 0.12, 'none')
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database='project', csv=False):
		with open(self.file_name, encoding='utf-8-sig') as source:
			if not csv:
				next(source, '')
			header = next(source, '').replace(',', ' ').split()
			if len(header) > 54 or set(header).intersection(self.candidate_tail[:-1]):
				raise ValueError('This Editor cannot import the 58-column plant format into SQLite. '
								 'Select the file as a plant reference when writing candidate inputs.')

		if database == 'project':
			self.read_default_table(project_parmdb.Plants_plt, project_base.db, 53, ignore_id_col=True, csv=csv)
		else:
			self.read_default_table(datasets_parmdb.Plants_plt, datasets_base.db, 53, ignore_id_col=True, csv=csv)

	def write(self, database='project', csv=False, candidate_reference=None):
		if database == 'project':
			table = project_parmdb.Plants_plt
		else:
			table = datasets_parmdb.Plants_plt

		if candidate_reference is not None:
			if csv:
				raise ValueError('The candidate plant format is a SWAT+ text file, not an Editor CSV export.')
			return self.write_candidate(table, candidate_reference)
		if csv:
			self.write_default_csv(table, True)
		else:
			self.write_custom_query_table(table, table.select().order_by(table.name), True, format_description=True, precision_overrides={'days_mat': 0, 'yrs_mat': 0})

	@classmethod
	def read_candidate_reference(cls, file_name):
		"""Read the eight fields that cannot be copied from a legacy project."""
		reference = {}
		with open(file_name, encoding='utf-8-sig') as source:
			next(source, '')
			header = [name.lower() for name in next(source, '').split()]
			if (len(header) != 58 or header[0] != 'name' or tuple(header[53:]) != cls.candidate_tail
					or any(header[index] != name for index, name in cls.candidate_columns.items())):
				raise ValueError(f'{file_name} does not have the 58-column candidate plant header.')

			for number, line in enumerate(source, start=3):
				fields = line.split()
				if not fields:
					continue
				name = fields[0].lower()
				try:
					if len(fields) != 58 or name in reference:
						raise ValueError()
					values = tuple(float(fields[index]) for index in (*cls.candidate_columns, 53, 54, 55))
					if not all(math.isfinite(value) for value in values):
						raise ValueError()
				except ValueError as error:
					raise ValueError(f'Invalid plant reference row {number} ({name}) in {file_name}.') from error
				reference[name] = (*values, fields[56])
		if not reference:
			raise ValueError(f'{file_name} has no plant reference records.')
		return reference

	def write_candidate(self, table, reference):
		source_fields = [field.name for field in table._meta.sorted_fields if field.name != 'id'][:53]
		headers = source_fields.copy()
		for index, name in self.candidate_columns.items():
			headers[index] = name

		lines = []
		fallbacks = []
		for plant in table.select().order_by(table.name).dicts():
			name = plant['name']
			candidate = reference.get(name.lower())
			if candidate is None:
				candidate = self.candidate_defaults
				fallbacks.append(name)
			values = [plant[field] for field in source_fields]
			for index, value in zip(self.candidate_columns, candidate):
				values[index] = value
			values.extend(candidate[4:])
			values.append(plant['description'] or 'null')

			tokens = []
			for field, value in zip((*headers, *self.candidate_tail), values):
				if field in ('days_mat', 'yrs_mat'):
					if not math.isfinite(value) or not float(value).is_integer():
						raise ValueError(f'Plant {name} has a non-integer {field}.')
					tokens.append(str(int(value)))
				elif isinstance(value, float):
					if not math.isfinite(value):
						raise ValueError(f'Plant {name} has a non-finite {field}.')
					tokens.append(format(value, '.15g'))
				else:
					text = '_'.join(str(value).split())
					if value is None or not text:
						raise ValueError(f'Plant {name} has an empty {field}.')
					if any(char in text for char in (',', '/', '"', "'", '*')):
						text = '"' + text.replace('"', '""') + '"'
					tokens.append(text)
			lines.append(' '.join(tokens))

		if lines:
			with open(self.file_name, 'w', encoding='utf-8') as output:
				self.write_meta_line(output)
				output.write(' '.join((*headers, *self.candidate_tail)) + '\n')
				output.write('\n'.join(lines) + '\n')
		return fallbacks


class Fertilizer_frt(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database ='project'):
		if database == 'project':
			self.read_default_table(project_parmdb.Fertilizer_frt, project_base.db, 0, ignore_id_col=True)
		else:
			self.read_default_table(datasets_parmdb.Fertilizer_frt, datasets_base.db, 0, ignore_id_col=True)

	def write(self):
		self.write_default_table(db.Fertilizer_frt, True)


class Tillage_til(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database ='project'):
		if database == 'project':
			self.read_default_table(project_parmdb.Tillage_til, project_base.db, 0, ignore_id_col=True)
		else:
			self.read_default_table(datasets_parmdb.Tillage_til, datasets_base.db, 0, ignore_id_col=True)

	def write(self):
		self.write_default_table(db.Tillage_til, True)


class Pesticide_pst(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database ='project'):
		if database == 'project':
			self.read_default_table(project_parmdb.Pesticide_pst, project_base.db, 0, ignore_id_col=True)
		else:
			self.read_default_table(datasets_parmdb.Pesticide_pst, datasets_base.db, 0, ignore_id_col=True)

	def write(self):
		self.write_default_table(db.Pesticide_pst, True)


class Urban_urb(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database ='project'):
		if database == 'project':
			self.read_default_table(project_parmdb.Urban_urb, project_base.db, 0, ignore_id_col=True)
		else:
			self.read_default_table(datasets_parmdb.Urban_urb, datasets_base.db, 0, ignore_id_col=True)

	def write(self):
		self.write_default_table(db.Urban_urb, True)


class Septic_sep(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database ='project'):
		"""
		Read a septic.sep text file into the database.
		NOTE: CURRENTLY THERE IS AN EXTRA NUMERIC COLUMN BEFORE THE DESCRIPTION.
		:param database: project or datasets
		:return:
		"""
		file = open(self.file_name, "r")

		i = 1
		septics = []
		for line in file:
			if i > 2:
				val = line.split()
				self.check_cols(val, 13, 'septic')

				sep = {
					'name': val[0].lower(),
					'q_rate': val[1],
					'bod': val[2],
					'tss': val[3],
					'nh4_n': val[4],
					'no3_n': val[5],
					'no2_n': val[6],
					'org_n': val[7],
					'min_p': val[8],
					'org_p': val[9],
					'fcoli': val[10],
					'description': val[12] if val[12] != 'null' else None  # 12 index because extra column
				}
				septics.append(sep)
			i += 1

		if database == 'project':
			db_lib.bulk_insert(project_base.db, project_parmdb.Septic_sep, septics)
		else:
			db_lib.bulk_insert(datasets_base.db, datasets_parmdb.Septic_sep, septics)

	def write(self):
		self.write_default_table(db.Septic_sep, True)


class Snow_sno(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database='project'):
		if database == 'project':
			self.read_default_table(project_parmdb.Snow_sno, project_base.db, 0, ignore_id_col=True)
		else:
			self.read_default_table(datasets_parmdb.Snow_sno, datasets_base.db, 0, ignore_id_col=True)

	def write(self):
		self.write_default_table(db.Snow_sno, True)
		
		
class Pathogens_pth(BaseFileModel):
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database ='project'):
		if database == 'project':
			self.read_default_table(project_parmdb.Pathogens_pth, project_base.db, 0, ignore_id_col=True)
		else:
			self.read_default_table(datasets_parmdb.Pathogens_pth, datasets_base.db, 0, ignore_id_col=True)

	def write(self):
		self.write_default_table(db.Pathogens_pth, True)
