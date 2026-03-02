@echo off
REM Revo SDK C++ Build Script for Windows

echo Building Revo SDK (C++)...

cd cpp

if not exist build (
    mkdir build
)

cd build

echo Running CMake...
cmake ..

if %errorlevel% neq 0 (
    echo CMake configuration failed!
    pause
    exit /b 1
)

echo Building...
cmake --build . --config Release

if %errorlevel% neq 0 (
    echo Build failed!
    pause
    exit /b 1
)

echo Build successful!
echo.
echo Executable location: cpp\build\Release\keyboard_control.exe
echo.

pause
