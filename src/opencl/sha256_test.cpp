#define CL_TARGET_OPENCL_VERSION 120

#include <CL/cl.h>
#include "../common/sha256.hpp"

#include <iostream>
#include <fstream>
#include <sstream>
#include <iomanip>
#include <vector>
#include <string>
#include <cstdlib>

void check(cl_int error)
{
    if (error != CL_SUCCESS) {
        std::cerr << "OpenCL error: " << error << '\n';
        std::exit(1);
    }
}

int main()
{
    cl_int error;

    cl_platform_id platform;
    cl_device_id device;

    check(clGetPlatformIDs(1, &platform, nullptr));

    check(clGetDeviceIDs(
        platform, CL_DEVICE_TYPE_GPU,
        1, &device, nullptr
    ));

    cl_context context = clCreateContext(
        nullptr, 1, &device,
        nullptr, nullptr, &error
    );

    check(error);

    cl_command_queue queue = clCreateCommandQueue(
        context, device, 0, &error
    );

    check(error);

    std::ifstream input("src/opencl/sha256.cl");

    if (!input) {
        std::cerr << "Nie mozna otworzyc kernela\n";
        return 1;
    }

    std::stringstream stream;
    stream << input.rdbuf();

    std::string source = stream.str();
    const char* source_ptr = source.c_str();

    cl_program program = clCreateProgramWithSource(
        context, 1, &source_ptr, nullptr, &error
    );

    check(error);

    error = clBuildProgram(
        program, 1, &device,
        "-cl-std=CL1.2", nullptr, nullptr
    );

    if (error != CL_SUCCESS) {

        size_t log_size;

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

    std::vector<std::string> messages = {
        "",
        "abc",
        "hello world",
        std::string(55, 'A'),
        std::string(56, 'A'),
        std::string(63, 'A'),
        std::string(64, 'A'),
        std::string(65, 'A'),
        std::string(1000, 'A'),
        std::string(65536, 'A')
    };

    std::vector<cl_uchar> data;
    std::vector<cl_ulong> offsets;
    std::vector<cl_ulong> lengths;

    for (const auto& message : messages) {

        offsets.push_back(data.size());
        lengths.push_back(message.size());

        data.insert(
            data.end(),
            message.begin(),
            message.end()
        );
    }

    cl_uint count = messages.size();

    std::vector<cl_uchar> hashes(count * 32);

    cl_mem data_buffer = clCreateBuffer(
        context,
        CL_MEM_READ_ONLY | CL_MEM_COPY_HOST_PTR,
        data.size(),
        data.data(),
        &error
    );

    check(error);

    cl_mem offset_buffer = clCreateBuffer(
        context,
        CL_MEM_READ_ONLY | CL_MEM_COPY_HOST_PTR,
        offsets.size() * sizeof(cl_ulong),
        offsets.data(),
        &error
    );

    check(error);

    cl_mem length_buffer = clCreateBuffer(
        context,
        CL_MEM_READ_ONLY | CL_MEM_COPY_HOST_PTR,
        lengths.size() * sizeof(cl_ulong),
        lengths.data(),
        &error
    );

    check(error);

    cl_mem hash_buffer = clCreateBuffer(
        context,
        CL_MEM_WRITE_ONLY,
        hashes.size(),
        nullptr,
        &error
    );

    check(error);

    check(clSetKernelArg(
        kernel, 0, sizeof(cl_mem), &data_buffer
    ));

    check(clSetKernelArg(
        kernel, 1, sizeof(cl_mem), &offset_buffer
    ));

    check(clSetKernelArg(
        kernel, 2, sizeof(cl_mem), &length_buffer
    ));

    check(clSetKernelArg(
        kernel, 3, sizeof(cl_mem), &hash_buffer
    ));

    check(clSetKernelArg(
        kernel, 4, sizeof(cl_uint), &count
    ));

    size_t global_size = count;

    check(clEnqueueNDRangeKernel(
        queue, kernel, 1,
        nullptr, &global_size, nullptr,
        0, nullptr, nullptr
    ));

    check(clEnqueueReadBuffer(
        queue, hash_buffer, CL_TRUE,
        0, hashes.size(), hashes.data(),
        0, nullptr, nullptr
    ));

    bool all_correct = true;

    for (size_t i = 0; i < messages.size(); ++i) {

        SHA256 cpu;

        if (!messages[i].empty()) {
            cpu.update(
                reinterpret_cast<const uint8_t*>(
                    messages[i].data()
                ),
                messages[i].size()
            );
        }

        std::string cpu_hash = cpu.final();

        std::ostringstream gpu_result;

        gpu_result << std::hex << std::setfill('0');

        for (int j = 0; j < 32; ++j) {
            gpu_result << std::setw(2)
                       << (unsigned int)hashes[i * 32 + j];
        }

        std::string gpu_hash = gpu_result.str();

        bool correct = cpu_hash == gpu_hash;

        std::cout << "Test " << i + 1
                  << " | bytes=" << messages[i].size()
                  << " | " << (correct ? "PASS" : "FAIL")
                  << '\n';

        std::cout << "CPU: " << cpu_hash << '\n';
        std::cout << "GPU: " << gpu_hash << "\n\n";

        if (!correct)
            all_correct = false;
    }

    clReleaseMemObject(data_buffer);
    clReleaseMemObject(offset_buffer);
    clReleaseMemObject(length_buffer);
    clReleaseMemObject(hash_buffer);

    clReleaseKernel(kernel);
    clReleaseProgram(program);
    clReleaseCommandQueue(queue);
    clReleaseContext(context);

    std::cout << "SHA-256 GPU validation: "
              << (all_correct ? "PASS" : "FAIL")
              << '\n';

    return all_correct ? 0 : 1;
}
