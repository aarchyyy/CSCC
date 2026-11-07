# CMakeLists.txt — 学生本地自测框架构建脚本
# 参赛者只需填写 solution_template.hip 中的实现，运行本框架即可验证正确性与性能。
cmake_minimum_required(VERSION 3.16)
project(ns_spmm_student LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Use identical -O3 Release flags for both the unchanged baseline and candidates.
# No fast-math. A plain run_all.sh build uses this reproducible default.
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

find_package(HIP REQUIRED)

set(SRC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../1_源代码")

# DTK 25.04 提供传统 hip_add_executable；标准 ROCm/CMake 环境可退回原生 HIP。
if(COMMAND hip_add_executable)
    hip_add_executable(test_spmm
        ${SRC_DIR}/solution_template.hip
        ${SRC_DIR}/test_spmm.hip
    )
else()
    enable_language(HIP)
    set(CMAKE_HIP_STANDARD 17)
    set(CMAKE_HIP_STANDARD_REQUIRED ON)
    set_source_files_properties(
        ${SRC_DIR}/solution_template.hip
        ${SRC_DIR}/test_spmm.hip
        PROPERTIES LANGUAGE HIP
    )
    add_executable(test_spmm
        ${SRC_DIR}/solution_template.hip
        ${SRC_DIR}/test_spmm.hip
    )
endif()

target_include_directories(test_spmm PRIVATE ${SRC_DIR} ${CMAKE_CURRENT_SOURCE_DIR})
