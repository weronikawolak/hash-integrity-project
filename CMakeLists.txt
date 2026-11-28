cmake_minimum_required(VERSION 3.16)

project(hash_integrity_project LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(OpenMP REQUIRED)
find_package(MPI REQUIRED)

add_executable(hashcheck
    src/common/sha256.cpp
    src/common/file_utils.cpp
    src/common/manifest.cpp
    src/sequential/main.cpp
)

target_compile_options(
    hashcheck
    PRIVATE
    -O2
)

add_executable(hashcheck_omp
    src/common/sha256.cpp
    src/common/file_utils.cpp
    src/common/manifest.cpp
    src/openmp/main.cpp
)

target_compile_options(
    hashcheck_omp
    PRIVATE
    -O2
)

target_link_libraries(
    hashcheck_omp
    PRIVATE
    OpenMP::OpenMP_CXX
)

add_executable(hashcheck_mpi
    src/common/sha256.cpp
    src/common/file_utils.cpp
    src/common/manifest.cpp
    src/mpi/main.cpp
)

target_compile_options(
    hashcheck_mpi
    PRIVATE
    -O2
)

target_link_libraries(
    hashcheck_mpi
    PRIVATE
    MPI::MPI_CXX
)

find_package(OpenCL REQUIRED)

add_executable(opencl_test
    src/opencl/device_test.cpp
)

target_link_libraries(
    opencl_test
    PRIVATE
    OpenCL::OpenCL
)

add_executable(opencl_sha256_test
    src/opencl/sha256_test.cpp
    src/common/sha256.cpp
)

target_compile_options(
    opencl_sha256_test PRIVATE -O2
)

target_link_libraries(
    opencl_sha256_test
    PRIVATE OpenCL::OpenCL
)

add_executable(hashcheck_opencl
    src/opencl/main.cpp
    src/common/manifest.cpp
    src/common/file_utils.cpp
    src/common/sha256.cpp
)

target_compile_options(
    hashcheck_opencl PRIVATE -O2
)

target_link_libraries(
    hashcheck_opencl
    PRIVATE OpenCL::OpenCL
)
