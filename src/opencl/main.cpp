#define CL_TARGET_OPENCL_VERSION 120

#include <CL/cl.h>
#include "../common/manifest.hpp"

#include <algorithm>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;

struct FileInfo
{
    fs::path full_path;
    std::string relative_path;
    uint64_t size;
};

struct Timings
{
    double grouping = 0;
    double packing = 0;
    double upload = 0;
    double kernel = 0;
    double download = 0;
};

double elapsed(Clock::time_point start)
{
    return std::chrono::duration<double>(
        Clock::now() - start
    ).count();
}

void check(cl_int error)
{
    if (error != CL_SUCCESS) {
        throw std::runtime_error(
            "OpenCL error: " + std::to_string(error)
        );
    }
}

std::string to_hex(const cl_uchar* hash)
{
    std::ostringstream out;

    out << std::hex << std::setfill('0');

    for (int i = 0; i < 32; ++i) {
        out << std::setw(2)
            << static_cast<unsigned int>(hash[i]);
    }

    return out.str();
}

std::vector<FileInfo> scan_files(
    const std::string& directory
)
{
    fs::path root = fs::absolute(directory);

    if (!fs::is_directory(root)) {
        throw std::runtime_error(
            "Nieprawidlowy katalog"
        );
    }

    std::vector<FileInfo> files;

    for (const auto& entry :
         fs::recursive_directory_iterator(root)) {

        if (entry.is_regular_file()) {
            files.push_back({
                entry.path(),
                fs::relative(
                    entry.path(), root
                ).generic_string(),
                entry.file_size()
            });
        }
    }

    std::sort(
        files.begin(),
        files.end(),
        [](const FileInfo& a, const FileInfo& b) {
            return a.relative_path < b.relative_path;
        }
    );

    return files;
}

int main(int argc, char* argv[])
{
    if (argc != 7) {
        std::cerr
            << "Uzycie: " << argv[0]
            << " create <katalog> <manifest.json>"
            << " <batch_MiB> <local_size>"
            << " <original|grouped>\n";

        return 1;
    }

    try {
        const std::string mode = argv[1];
        const std::string directory = argv[2];
        const std::string output = argv[3];

        const size_t batch_limit =
            std::stoull(argv[4]) * 1024ULL * 1024ULL;

        const size_t local_size =
            std::stoull(argv[5]);

        const std::string grouping = argv[6];

        if (mode != "create" ||
            batch_limit == 0 ||
            local_size == 0 ||
            (grouping != "original" &&
             grouping != "grouped")) {

            throw std::runtime_error(
                "Nieprawidlowe argumenty"
            );
        }

        const auto total_start = Clock::now();

        Timings timings;

        auto files = scan_files(directory);

        if (grouping == "grouped") {

            const auto start = Clock::now();

            std::stable_sort(
                files.begin(),
                files.end(),
                [](const FileInfo& a,
                   const FileInfo& b) {
                    return a.size < b.size;
                }
            );

            timings.grouping = elapsed(start);
        }

        cl_int error;
        cl_platform_id platform;
        cl_device_id device;

        check(clGetPlatformIDs(
            1, &platform, nullptr
        ));

        check(clGetDeviceIDs(
            platform, CL_DEVICE_TYPE_GPU,
            1, &device, nullptr
        ));

        char device_name[256];

        check(clGetDeviceInfo(
            device, CL_DEVICE_NAME,
            sizeof(device_name),
            device_name, nullptr
        ));

        size_t max_local_size;
        cl_ulong max_allocation;

        check(clGetDeviceInfo(
            device, CL_DEVICE_MAX_WORK_GROUP_SIZE,
            sizeof(max_local_size),
            &max_local_size, nullptr
        ));

        check(clGetDeviceInfo(
            device, CL_DEVICE_MAX_MEM_ALLOC_SIZE,
            sizeof(max_allocation),
            &max_allocation, nullptr
        ));

        if (local_size > max_local_size ||
            batch_limit > max_allocation) {
            throw std::runtime_error(
                "Przekroczono limity GPU"
            );
        }

        cl_context context = clCreateContext(
            nullptr, 1, &device,
            nullptr, nullptr, &error
        );

        check(error);

        cl_command_queue queue =
            clCreateCommandQueue(
                context, device,
                CL_QUEUE_PROFILING_ENABLE,
                &error
            );

        check(error);

        std::ifstream kernel_file(
            "src/opencl/sha256.cl"
        );

        if (!kernel_file) {
            throw std::runtime_error(
                "Nie mozna otworzyc kernela"
            );
        }

        std::stringstream kernel_stream;
        kernel_stream << kernel_file.rdbuf();

        std::string source = kernel_stream.str();
        const char* source_ptr = source.c_str();

        cl_program program =
            clCreateProgramWithSource(
                context, 1, &source_ptr,
                nullptr, &error
            );

        check(error);

        error = clBuildProgram(
            program, 1, &device,
            "-cl-std=CL1.2",
            nullptr, nullptr
        );

        if (error != CL_SUCCESS) {

            size_t log_size = 0;

            clGetProgramBuildInfo(
                program, device,
                CL_PROGRAM_BUILD_LOG,
                0, nullptr, &log_size
            );

            std::vector<char> log(log_size);

            clGetProgramBuildInfo(
                program, device,
                CL_PROGRAM_BUILD_LOG,
                log_size, log.data(), nullptr
            );

            std::cerr << log.data() << '\n';

            check(error);
        }

        cl_kernel kernel = clCreateKernel(
            program, "sha256_batch", &error
        );

        check(error);

        size_t kernel_max_local;

        check(clGetKernelWorkGroupInfo(
            kernel, device,
            CL_KERNEL_WORK_GROUP_SIZE,
            sizeof(kernel_max_local),
            &kernel_max_local, nullptr
        ));

        if (local_size > kernel_max_local) {
            throw std::runtime_error(
                "Local size przekracza limit kernela"
            );
        }

        const auto processing_start = Clock::now();

        std::vector<ManifestEntry> manifest;

        size_t position = 0;
        size_t batches = 0;
        uint64_t total_bytes = 0;

        while (position < files.size()) {

            auto packing_start = Clock::now();

            std::vector<cl_uchar> data;
            std::vector<cl_ulong> offsets;
            std::vector<cl_ulong> lengths;

            const size_t first = position;

            while (position < files.size()) {

                const auto& file = files[position];

                if (file.size > batch_limit) {
                    throw std::runtime_error(
                        "Plik wiekszy od limitu batcha: "
                        + file.relative_path
                    );
                }

                if (!offsets.empty() &&
                    data.size() + file.size >
                    batch_limit) {
                    break;
                }

                offsets.push_back(data.size());
                lengths.push_back(file.size);

                const size_t old_size = data.size();

                data.resize(old_size + file.size);

                std::ifstream input(
                    file.full_path,
                    std::ios::binary
                );

                if (!input) {
                    throw std::runtime_error(
                        "Blad odczytu pliku"
                    );
                }

                if (file.size > 0) {

                    input.read(
                        reinterpret_cast<char*>(
                            data.data() + old_size
                        ),
                        file.size
                    );

                    if (!input) {
                        throw std::runtime_error(
                            "Niepelny odczyt pliku"
                        );
                    }
                }

                if (input.peek() !=
                    std::char_traits<char>::eof()) {
                    throw std::runtime_error(
                        "Plik zmienil rozmiar"
                    );
                }

                total_bytes += file.size;
                ++position;
            }

            if (data.empty()) {
                data.push_back(0);
            }

            const cl_uint count = offsets.size();

            std::vector<cl_uchar> hashes(count * 32);

            timings.packing += elapsed(packing_start);

            auto upload_start = Clock::now();

            cl_mem data_buffer = clCreateBuffer(
                context,
                CL_MEM_READ_ONLY |
                CL_MEM_COPY_HOST_PTR,
                data.size(), data.data(),
                &error
            );

            check(error);

            cl_mem offsets_buffer = clCreateBuffer(
                context,
                CL_MEM_READ_ONLY |
                CL_MEM_COPY_HOST_PTR,
                offsets.size() * sizeof(cl_ulong),
                offsets.data(), &error
            );

            check(error);

            cl_mem lengths_buffer = clCreateBuffer(
                context,
                CL_MEM_READ_ONLY |
                CL_MEM_COPY_HOST_PTR,
                lengths.size() * sizeof(cl_ulong),
                lengths.data(), &error
            );

            check(error);

            cl_mem hashes_buffer = clCreateBuffer(
                context, CL_MEM_WRITE_ONLY,
                hashes.size(), nullptr, &error
            );

            check(error);

            timings.upload += elapsed(upload_start);

            check(clSetKernelArg(
                kernel, 0, sizeof(cl_mem),
                &data_buffer
            ));

            check(clSetKernelArg(
                kernel, 1, sizeof(cl_mem),
                &offsets_buffer
            ));

            check(clSetKernelArg(
                kernel, 2, sizeof(cl_mem),
                &lengths_buffer
            ));

            check(clSetKernelArg(
                kernel, 3, sizeof(cl_mem),
                &hashes_buffer
            ));

            check(clSetKernelArg(
                kernel, 4, sizeof(cl_uint),
                &count
            ));

            const size_t global_size =
                ((count + local_size - 1) /
                 local_size) * local_size;

            cl_event kernel_event;

            check(clEnqueueNDRangeKernel(
                queue, kernel, 1,
                nullptr, &global_size,
                &local_size,
                0, nullptr, &kernel_event
            ));

            check(clWaitForEvents(
                1, &kernel_event
            ));

            cl_ulong kernel_start;
            cl_ulong kernel_end;

            check(clGetEventProfilingInfo(
                kernel_event,
                CL_PROFILING_COMMAND_START,
                sizeof(kernel_start),
                &kernel_start, nullptr
            ));

            check(clGetEventProfilingInfo(
                kernel_event,
                CL_PROFILING_COMMAND_END,
                sizeof(kernel_end),
                &kernel_end, nullptr
            ));

            timings.kernel +=
                (kernel_end - kernel_start) * 1e-9;

            auto download_start = Clock::now();

            check(clEnqueueReadBuffer(
                queue, hashes_buffer, CL_TRUE,
                0, hashes.size(), hashes.data(),
                0, nullptr, nullptr
            ));

            timings.download +=
                elapsed(download_start);

            for (size_t i = 0; i < count; ++i) {

                const auto& file = files[first + i];

                manifest.push_back({
                    file.relative_path,
                    file.size,
                    to_hex(hashes.data() + i * 32)
                });
            }

            clReleaseEvent(kernel_event);
            clReleaseMemObject(data_buffer);
            clReleaseMemObject(offsets_buffer);
            clReleaseMemObject(lengths_buffer);
            clReleaseMemObject(hashes_buffer);

            ++batches;
        }

        const double processing_time =
            elapsed(processing_start);

        std::sort(
            manifest.begin(),
            manifest.end(),
            [](const ManifestEntry& a,
               const ManifestEntry& b) {
                return a.path < b.path;
            }
        );

        save_manifest_json(manifest, output);

        clReleaseKernel(kernel);
        clReleaseProgram(program);
        clReleaseCommandQueue(queue);
        clReleaseContext(context);

        const double total_time =
            elapsed(total_start);

        std::cout << std::fixed
                  << std::setprecision(6);

        std::cout << "GPU: " << device_name << '\n';
        std::cout << "Pliki: " << manifest.size() << '\n';
        std::cout << "Bajty: " << total_bytes << '\n';
        std::cout << "Batche: " << batches << '\n';
        std::cout << "Local size: " << local_size << '\n';
        std::cout << "Grouping: " << grouping << '\n';

        std::cout << "Czas grupowania: "
                  << timings.grouping << " s\n";

        std::cout << "Czas pakowania: "
                  << timings.packing << " s\n";

        std::cout << "Czas upload: "
                  << timings.upload << " s\n";

        std::cout << "Czas kernela: "
                  << timings.kernel << " s\n";

        std::cout << "Czas download: "
                  << timings.download << " s\n";

        std::cout << "Czas przetwarzania: "
                  << processing_time << " s\n";

        std::cout << "Czas calkowity: "
                  << total_time << " s\n";

        std::cout << "Manifest zapisany: "
                  << output << '\n';
    }
    catch (const std::exception& e) {

        std::cerr << "Blad: "
                  << e.what() << '\n';

        return 1;
    }

    return 0;
}
