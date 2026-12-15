import math
import re

from peewee import fn

from .base import BaseFileModel
from database.project import base as project_base
from database.project import hru_parm_db as project_parmdb
from database.datasets import base as datasets_base
from database.datasets import hru_parm_db as datasets_parmdb
from database import lib as db_lib, plant_layout, pesticide_layout

from helpers import utils
import database.project.hru_parm_db as db


class Plants_plt(BaseFileModel):
	# Read the SWAT+ text format, including Fortran's doubled quotes.
	token = re.compile(r"""(?:^|\s+)(?:"(?:[^"]|"")*"|'(?:[^']|'')*'|[^\s'"]+)(?=\s|$)""")
	text_fields = {'name', 'plnt_typ', 'gro_trig', 'plant_class', 'description'}
	integer_fields = {'days_mat', 'yrs_mat'}

	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	@classmethod
	def plant_fields(cls):
		fields = [field.name for field in project_parmdb.Plants_plt._meta.sorted_fields
				  if field.name not in {'id', 'description'}]
		for index, name in plant_layout.REPLACEMENTS.items():
			fields[index] = name
		return (*fields, *plant_layout.FIELDS[4:], 'description')

	@classmethod
	def plant_header(cls):
		return tuple('class' if field == 'plant_class' else field for field in cls.plant_fields())

	def read(self, database='project', csv=False):
		table = project_parmdb.Plants_plt if database == 'project' else datasets_parmdb.Plants_plt
		database = table._meta.database
		with open(self.file_name, encoding='utf-8-sig') as source:
			if not csv:
				next(source, '')
			header = tuple(next(source, '').lower().replace(',', ' ').split())
		if len(header) > 54 or set(header).intersection(plant_layout.TAIL[:-1]):
			if csv:
				raise ValueError('Import the 58-column plant file as SWAT+ text, not as an Editor CSV.')
			plant_layout.import_records(database.database, self.read_records(self.file_name))
		else:
			self.read_default_table(table, database, 53, ignore_id_col=True, csv=csv)

	@classmethod
	def read_records(cls, file_name):
		"""Validate all fields before starting a database transaction."""
		records = []
		names = set()
		field_names = cls.plant_fields()
		with open(file_name, encoding='utf-8-sig') as source:
			next(source, '')
			header = tuple(next(source, '').lower().split())
			if header != cls.plant_header():
				raise ValueError(f'{file_name} does not have the expected 58-column plant header.')
			for line_number, line in enumerate(source, start=3):
				line = line.strip()
				if not line:
					continue
				matches = [match.group(0) for match in cls.token.finditer(line)]
				if len(matches) != len(field_names) or ''.join(matches) != line:
					raise ValueError(f'{file_name}, line {line_number}: expected 58 plant fields.')
				record = {}
				for field, token in zip(field_names, matches):
					try:
						record[field] = cls.parse_field(field, token.strip())
					except ValueError as error:
						raise ValueError(f'{file_name}, line {line_number}: invalid {field}.') from error
				name = record['name'].casefold()
				if name in names:
					raise ValueError(f'{file_name}, line {line_number}: duplicate plant {name}.')
				names.add(name)
				records.append(record)
		if not records:
			raise ValueError(f'{file_name} has no plant records.')
		return records

	@classmethod
	def parse_field(cls, field, text):
		if field in cls.text_fields:
			if text[0] in "\"'":
				value = text[1:-1].replace(text[0] * 2, text[0])
			else:
				if field != 'description' and any(char in text for char in ',/*'):
					raise ValueError(text)
				value = text
				if field == 'description' and value.casefold() == 'null':
					return None
			if not value or (field == 'name' and any(char.isspace() for char in value)):
				raise ValueError(text)
			return value
		if field in cls.integer_fields:
			if not re.fullmatch(r'[+-]?[0-9]+', text):
				raise ValueError(text)
			return int(text)
		if not re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eEdD][+-]?[0-9]+)?', text):
			raise ValueError(text)
		value = float(text.replace('D', 'e').replace('d', 'e'))
		if not math.isfinite(value):
			raise ValueError(text)
		return value

	@classmethod
	def read_reference(cls, file_name):
		return {record['name'].casefold(): tuple(record[field] for field in plant_layout.FIELDS)
				for record in cls.read_records(file_name)}

	def write(self, database='project', csv=False, reference=None):
		table = project_parmdb.Plants_plt if database == 'project' else datasets_parmdb.Plants_plt
		if csv:
			self.write_default_csv(table, True)
			return

		db_file = table._meta.database.database
		plant_layout.migrate(db_file, reference or {})
		fields = self.plant_fields()
		plants, review = plant_layout.project_rows(db_file, fields)
		lines = []
		for plant in plants:
			tokens = []
			for field in fields:
				try:
					tokens.append(self.format_field(field, plant[field]))
				except ValueError as error:
					raise ValueError(f'Plant {plant["name"]} has an invalid {field}.') from error
			lines.append(' '.join(tokens))
		if lines:
			with open(self.file_name, 'w', encoding='utf-8') as output:
				self.write_meta_line(output)
				output.write(' '.join(self.plant_header()) + '\n')
				output.write('\n'.join(lines) + '\n')
		return review

	@classmethod
	def format_field(cls, field, value):
		if field in cls.text_fields:
			if field == 'description' and value in (None, ''):
				return 'null'
			if value is None or not str(value).strip():
				raise ValueError(value)
			text = str(value)
			if '\n' in text or '\r' in text:
				raise ValueError(text)
			if field != 'description':
				text = '_'.join(text.split())
			if text.casefold() == 'null' or any(char.isspace() or char in ',/"\'*' for char in text):
				text = '"' + text.replace('"', '""') + '"'
			return text
		if value is None or not math.isfinite(value):
			raise ValueError(value)
		if field in cls.integer_fields:
			if not float(value).is_integer():
				raise ValueError(value)
			return str(int(value))
		return format(value, '.15g')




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


class Manure_om_frt(BaseFileModel):
	"""manure_om.frt, read by SWAT+ manure_orgmin_read.f90 (opened by name, not listed in file.cio)."""
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database='project'):
		if database == 'project':
			self.read_default_table(project_parmdb.Manure_om_frt, project_base.db, 0, ignore_id_col=True)
		else:
			self.read_default_table(datasets_parmdb.Manure_om_frt, datasets_base.db, 0, ignore_id_col=True)

	def write(self):
		self.write_default_table(db.Manure_om_frt, True)


class Manure_db_frt(BaseFileModel):
	"""manure_db.frt, read by SWAT+ manure_db_read.f90 (opened by name, not listed in file.cio)."""
	def __init__(self, file_name, version=None, swat_version=None):
		self.file_name = file_name
		self.version = version
		self.swat_version = swat_version

	def read(self, database='project'):
		if database == 'project':
			self.read_default_table(project_parmdb.Manure_db_frt, project_base.db, 0, ignore_id_col=True)
		else:
			self.read_default_table(datasets_parmdb.Manure_db_frt, datasets_base.db, 0, ignore_id_col=True)

	def write(self):
		self.write_default_table(db.Manure_db_frt, True)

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

	def read(self, database='project'):
		table = project_parmdb.Pesticide_pst if database == 'project' else datasets_parmdb.Pesticide_pst
		rows = []
		with open(self.file_name, encoding='utf-8-sig') as source:
			next(source, '')
			header = next(source, '').lower().split()
			settings = pesticide_layout.DEFAULTS.keys() & set(header)
			if settings and settings != pesticide_layout.DEFAULTS.keys():
				raise ValueError(f'{self.file_name}: the two pesticide settings must be supplied together.')
			fields = [field.name for field in table._meta.sorted_fields
					  if field.name not in ('id', 'description')
					  and (field.name not in pesticide_layout.DEFAULTS or field.name in settings)]
			for line_no, line in enumerate(source, start=3):
				if not line.strip():
					continue
				tokens = line.strip().split(maxsplit=len(fields))
				if len(tokens) < len(fields):
					raise ValueError(f'{self.file_name}, line {line_no}: missing pesticide fields.')
				record = {'name': tokens[0]}
				try:
					for field, token in zip(fields[1:], tokens[1:]):
						value = float(token.replace('D', 'E').replace('d', 'e'))
						if not math.isfinite(value):
							raise ValueError(token)
						record[field] = value
				except ValueError as error:
					raise ValueError(f'{self.file_name}, line {line_no}: invalid pesticide value for {field}.') from error
				record['description'] = None
				if len(tokens) > len(fields):
					description = tokens[-1]
					if description.startswith("'") and description.endswith("'"):
						description = description[1:-1].replace("''", "'")
					record['description'] = description or None
				rows.append(record)
		database = table._meta.database
		pesticide_layout.ensure_columns(database)
		db_lib.bulk_insert(database, table, rows)

	def write(self):
		table = db.Pesticide_pst
		description = fn.COALESCE(table.description, '')
		description = fn.QUOTE(fn.REPLACE(fn.REPLACE(description, '\r', ' '), '\n', ' ')).alias('description')
		fields = [description if field is table.description else field for field in table._meta.sorted_fields]
		self.write_custom_query_table(table, table.select(*fields).order_by(table.id), ignore_id_col=True)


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
		table = project_parmdb.Pathogens_pth if database == 'project' else datasets_parmdb.Pathogens_pth
		with open(self.file_name, encoding='utf-8-sig') as source:
			next(source, '')
			header = next(source, '').lower().split()

		ignored = () if 'swf' in header else ('swf',)
		self.read_default_table(table, table._meta.database, 19 - len(ignored), ignore_id_col=True, ignored_cols=ignored)

	def write(self):
		self.write_default_table(db.Pathogens_pth, True, ignored_cols=['swf'])
