# ARM交叉编译工具链配置文件

# 设置工具链前缀
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR arm)

# 设置工具链路径（可以通过环境变量或命令行参数覆盖）
if(NOT DEFINED TOOLCHAIN_PATH)
    set(TOOLCHAIN_PATH "/home/root/toolchains/toolchain-test")
endif()

# 检查工具链路径是否存在
if(NOT EXISTS ${TOOLCHAIN_PATH})
    message(WARNING "Toolchain path does not exist: ${TOOLCHAIN_PATH}")
    message(WARNING "Please set TOOLCHAIN_PATH to the correct path")
endif()

# 不设置CMAKE_SYSROOT，避免影响本地编译
# set(CMAKE_SYSROOT "${TOOLCHAIN_PATH}/sysroot")

# 打印工具链配置信息
message(STATUS "Using ARM cross-compilation toolchain")
message(STATUS "Toolchain path: ${TOOLCHAIN_PATH}")
# message(STATUS "Sysroot: ${CMAKE_SYSROOT}")

# 设置编译器
set(CMAKE_C_COMPILER ${TOOLCHAIN_PATH}/bin/aarch64-none-linux-gnu-gcc)
set(CMAKE_CXX_COMPILER ${TOOLCHAIN_PATH}/bin/aarch64-none-linux-gnu-g++)

# 检查编译器是否存在
if(NOT EXISTS ${CMAKE_C_COMPILER})
    message(WARNING "C compiler not found: ${CMAKE_C_COMPILER}")
endif()

if(NOT EXISTS ${CMAKE_CXX_COMPILER})
    message(WARNING "C++ compiler not found: ${CMAKE_CXX_COMPILER}")
endif()

# 打印编译器信息
message(STATUS "C Compiler: ${CMAKE_C_COMPILER}")
message(STATUS "C++ Compiler: ${CMAKE_CXX_COMPILER}")

# 编译器标志，不使用sysroot
set(CMAKE_C_FLAGS "-pthread" CACHE STRING "" FORCE)
set(CMAKE_CXX_FLAGS "-pthread" CACHE STRING "" FORCE)

# 链接器标志，不使用sysroot
set(CMAKE_EXE_LINKER_FLAGS "-pthread" CACHE STRING "" FORCE)
set(CMAKE_SHARED_LINKER_FLAGS "-pthread" CACHE STRING "" FORCE)
set(CMAKE_MODULE_LINKER_FLAGS "-pthread" CACHE STRING "" FORCE)

message(STATUS "Cross-compilation toolchain configured successfully")