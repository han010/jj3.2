cmake_minimum_required(VERSION 3.10)
project(revo_sdk VERSION 1.0.1)

set(CMAKE_CXX_STANDARD 11)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# 打印工具链信息
message(STATUS "CMake System Name: ${CMAKE_SYSTEM_NAME}")
message(STATUS "CMake System Processor: ${CMAKE_SYSTEM_PROCESSOR}")
message(STATUS "CMake Cross Compiling: ${CMAKE_CROSSCOMPILING}")

# 打印编译器信息
message(STATUS "C Compiler: ${CMAKE_C_COMPILER}")
message(STATUS "C++ Compiler: ${CMAKE_CXX_COMPILER}")

# 打印工具链文件信息（如果使用）
if(CMAKE_TOOLCHAIN_FILE)
    message(STATUS "Toolchain File: ${CMAKE_TOOLCHAIN_FILE}")
else()
    set(CMAKE_EXE_LINKER_FLAGS "-L/usr/lib -L/lib" CACHE STRING "" FORCE)
endif()

# Windows下设置UTF-8编码选项
if(WIN32)
    add_compile_options("$<$<CXX_COMPILER_ID:MSVC>:/utf-8>")
    add_compile_options("$<$<C_COMPILER_ID:MSVC>:/utf-8>")
endif()

# 获取项目根目录
get_filename_component(PROJECT_ROOT_DIR ${CMAKE_CURRENT_SOURCE_DIR} DIRECTORY)

# 源文件
set(SDK_SOURCES
    src/xa_revosdk_ugv/protocol.cpp
    src/xa_revosdk_ugv/sdk.cpp
)

# 头文件目录
include_directories(${CMAKE_CURRENT_SOURCE_DIR}/include)

# 构建静态库
add_library(revo_sdk STATIC ${SDK_SOURCES})

# 平台特定设置
if(WIN32)
    # Windows平台
    target_link_libraries(revo_sdk ws2_32)
else()
    # Linux平台（包括主机和交叉编译）
    # 直接链接pthread库
    target_link_libraries(revo_sdk pthread)
    target_compile_options(revo_sdk PRIVATE -pthread)
    target_link_options(revo_sdk PRIVATE -pthread)
endif()

# 构建示例
add_executable(keyboard_control examples/keyboard_control.cpp)
target_include_directories(keyboard_control PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/include)

add_executable(path_tracking examples/path_tracking.cpp)
target_include_directories(path_tracking PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/include)

# 示例程序链接库
if(WIN32)
    # Windows平台
    target_link_libraries(keyboard_control revo_sdk ws2_32)
    target_link_libraries(path_tracking revo_sdk ws2_32)
else()
    # Linux平台（包括主机和交叉编译）
    # 直接链接pthread库
    target_link_libraries(keyboard_control revo_sdk -lpthread)
    target_compile_options(keyboard_control PRIVATE -pthread)
    target_link_options(keyboard_control PRIVATE -pthread)
    # 添加额外的链接选项确保正确链接
    target_link_options(keyboard_control PRIVATE "-Wl,--no-as-needed")
    
    target_link_libraries(path_tracking revo_sdk -lpthread)
    target_compile_options(path_tracking PRIVATE -pthread)
    target_link_options(path_tracking PRIVATE -pthread)
    target_link_options(path_tracking PRIVATE "-Wl,--no-as-needed")
endif()

# 安装规则
install(TARGETS revo_sdk
        ARCHIVE DESTINATION lib
        LIBRARY DESTINATION lib)

install(DIRECTORY include/
        DESTINATION include/revo_sdk)

install(TARGETS keyboard_control path_tracking
        RUNTIME DESTINATION bin)