The Windows and Linux x64 bundles on dev default to the SWAT+ plant-format release
candidate. SWAT+ 62.0.1 remains available for older projects.

Candidate source commit
c32bcd39af03645d0c9a7e75d8d4c5786bf8cea6
https://github.com/tugraskan/swatplus_ug/commit/c32bcd39af03645d0c9a7e75d8d4c5786bf8cea6

Windows x64
GNU Fortran 12.2, static runtime, Release build. The Windows GNU Release build
uses the same Fortran dialect and floating-point flags as GNU Release on Linux
(no debug bounds checks, floating-point traps or signaling NaNs). The model
source is unchanged.
SHA-256 89f3c934a5dbb0da4df2f054ab902609217769bcce453635d44257d1db3533d2

Linux x64
GNU build from the pinned source run, linked statically.
https://github.com/tugraskan/swatplus_ug/actions/runs/46734800916
SHA-256 eb676a0794b204b7101b2f2b8304543d46fa046ae7913330240dddaa2e93e018

If you would like to provide your own SWAT+ model version, you may copy your executable files into this folder, then open the exe-options.csv file and add a new row with the description and file name of your custom executable.

Caution: providing your own executables may cause errors if it is not compatible with the editor's default official release version. 
Changes in input or output file formats between model versions may cause errors.

--------------------------------------
Running the Model Outside SWAT+ Editor
--------------------------------------

If you have a static build (single executable file), you have two options:

Option 1: Copy the executable

1. Copy the executable file into your TxtInOut directory
2. Open a terminal in that directory
3. Run the executable

Option 2: Run from original location

1. Open a command prompt
2. Navigate to your TxtInOut folder: 

    cd "C:\My-Project\Scenarios\Default\TxtInOut"

3. Run the SWAT executable with its full path:

    "C:\Users\{YOUR_USERNAME}\SWATPlus\SWATPlusEditor\resources\app.asar.unpacked\static\swat_exe\{EXE_FILENAME_TO_RUN}.exe"

Note: Replace {YOUR_USERNAME} and {EXE_FILENAME} with your actual username and the correct executable name.