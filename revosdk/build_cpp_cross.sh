#!/bin/bash
# Revo SDK C++ Cross Compile Build Script

echo "Building Revo SDK (C++) for Cross Compilation..."

cd cpp

if [ ! -d "build" ]; then
    mkdir build
fi

cd build

echo "Running CMake with ARM toolchain..."
cmake -DCMAKE_TOOLCHAIN_FILE=../toolchain-arm.cmake ..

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

echo "Cross compilation build successful!"
echo ""
echo "Executable location: cpp/build/keyboard_control"
echo ""