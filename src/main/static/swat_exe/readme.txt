The Editor dev branch bundles SWAT+ built from swat-model/swatplus dev.

Source commit
5d5a7a5392dd85cb222d79b88a9e83fc562c624b (2026-12-14)
https://github.com/swat-model/swatplus/commit/5d5a7a5392dd85cb222d79b88a9e83fc562c624b
It includes the 58-column plants.plt reader (swat-model/swatplus#387) and the
print.prt gwflow_cell option.

Both builds use the repository's CMakeLists.txt, Release type (-O, no debug
checks or floating-point traps), linked statically, version tag 5d5a7a53.

Linux x64
GNU Fortran 13.3.0 (Ubuntu 24.04).
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DTAG=5d5a7a53
SHA-256 a95e8007f4ad9f173a0a5311600530e28098a66ee8681e4b975036871c83fb04

Windows x64
Cross-compiled on Ubuntu 24.04 with MinGW-w64 GNU Fortran 13 (win32 threads),
same CMake command plus a toolchain file setting CMAKE_SYSTEM_NAME=Windows and
x86_64-w64-mingw32-gfortran-win32. Imports only KERNEL32.dll and msvcrt.dll.
SHA-256 a845c94d69127b5a4443f4f1679d164b689c1e769e34d96d6859faf3e88ae547

macOS
No build is bundled; a macOS executable has to be built on a Mac.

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