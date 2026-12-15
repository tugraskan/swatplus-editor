### SWAT+ Editor (next release)

- Write 58-column plants.plt files for the bundled SWAT+ model. The first export fills the new fields in existing projects and identifies plants that received defaults for review.
- Import 58-column plants.plt files from the Plants screen. Existing plant IDs and project references are preserved.
- Export basin carbon and carbon layers in the formats the bundled SWAT+ model reads.
- Update bundled plant defaults from the authoritative reference database.
- Export the model's pesticide uptake settings and correct the pathogen minimum concentration column.
- Correct exports for HRUs with assigned fields, blank channel orders, and plant growth calibration regions.
- Include prepared place-of-use and point-of-diversion files through Run → Input Files for water allocation.
- Remove the green bean (grbn) plant and its dedicated land-use preset from new-project defaults. Existing projects retain their plant records.
- Bundle SWAT+ built from swat-model/swatplus dev 5d5a7a53 for Windows and Linux x64, replacing the plants-format candidate (c32bcd39). It reads NAM projects (codes.bsn event on) in the same 58-column plants.plt layout, so the Editor no longer refuses to write them.
- Add the print.prt gwflow cell output option (Run → Print settings → gwflow → Cells). SWAT+ executables older than swatplus 9ad57fe stop on this row.
- Stop writing hru_pump.gw, which SWAT+ no longer reads; an old copy is removed from the input files folder on export. The gwflow HRU pumping print option is hidden by default since current SWAT+ ignores it.
- Write manure_om.frt and manure_db.frt (115 records each, from the authoritative reference database, manure names without a trailing underscore) and point graze operations at manure records, which is where SWAT+ looks up the graze.ops fert name. Existing projects are converted when opened: dairy, beef, swine, sheep, goat and horse grazing use mw_da_sd, mw_bf_sd, mw_sw_sd, us_sh_sd, us_gt_sd and us_hr_sd; a graze operation whose fertilizer has no manure record is left without one (written as null) for you to choose.
- Calibration parameters: replace usle_c with lmf_mat and bank_exp with w_yr to match the names SWAT+ accepts. Existing projects keep usle_c or bank_exp only while a calibration still uses them.

### SWAT+ Editor 4.1.0

- Update to SWAT+ rev. 62.0.1
- Time-series recall (point source/inlet) data is re-enabled with SWAT+ rev. 62.0.1
- Rev. 62.0.1 also fixes bug from 62.0.0 in export coefficient (constant point source) input file structure, so this functionality is also restored
- Update nutrients.res columns: chla_co -> nsolr and secchi_co -> psolr; same default values used for both (1)
- Update file writing precision to integer for gwflow: lsucell_gw.area_m2 and codes_gw.disp_coef
- Update carbon.bsn column till_eff_days from type double to integer
- Bug fix: write the carbon_lyr.bsn file if carbon module is enabled
- Removed unused carbon=1 option in codes.bsn drop down list
- Developer feature: update reading exe-options.csv to have Linux and MacOS specific files with fallback to default to ease compiling on these platforms

### SWAT+ Editor 4.0.2

- Bug fix affecting gfortran compiling: print plants.plt days_mat and yrs_mat and parameters.bsn day_lag_max as integer instead of decimals.
- Work-around fix affecting instances where the model has an error exit code despite the model running successfully.

### SWAT+ Editor 4.0.1

- Bug fix related to codes_bsn/i_fpwet column name change giving an error on new project setups using an old swatplus_datasets.sqlite version.

### SWAT+ Editor 4.0.0

- Compatible with SWAT+ rev. 62
- gwflow structure updates (QSWAT+ v4.0 update is REQUIRED)
- Add carbon module (see basin section for carbon and carbon layers)
- Update print.prt to include gwflow options and legacy carbon options
- Time-series recall DISABLED (update to 4.1.0 to re-enable)

_Several breaking changes from v3.x. This version is NOT backwards compatible._
