#!/bin/bash
# Revo SDK C++ Build Script for Linux/Mac

echo "Building Revo SDK (C++)..."

cd "$(dirname "$0")"
cd cpp

if [ ! -d "build" ]; then
    mkdir build
fi

cd build

echo "Running CMake..."
cmake ..

if [ $? -ne 0 ]; then
    echo "CMake configuration failed!"
    exit 1
fi

echo "Building..."
cmake --build .

if [ $? -ne 0 ]; then
    echo "Build failed!"
    exit 1
fi

echo "Build successful!"
echo ""
echo "Executable location: cpp/build/keyboard_control"
echo ""