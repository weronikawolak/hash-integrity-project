#define CL_TARGET_OPENCL_VERSION 120

#include <CL/cl.h>
#include <iostream>
#include <stdexcept>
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
        platform,
        CL_DEVICE_TYPE_GPU,
        1,
        &device,
        nullptr
    ));

    char name[256];

    check(clGetDeviceInfo(
        device,
        CL_DEVICE_NAME,
        sizeof(name),
        name,
        nullptr
    ));

    std::cout << "GPU: " << name << '\n';

    cl_context context = clCreateContext(
        nullptr, 1, &device,
        nullptr, nullptr, &error
    );

    check(error);

    cl_command_queue queue = clCreateCommandQueue(
        context, device, 0, &error
    );

    check(error);

    const char* source = R"CLC(
        __kernel void square(__global int* data)
        {
            int i = get_global_id(0);
            data[i] = data[i] * data[i];
        }
    )CLC";

    cl_program program = clCreateProgramWithSource(
        context, 1, &source, nullptr, &error
    );

    check(error);

    error = clBuildProgram(
        program, 1, &device,
        nullptr, nullptr, nullptr
    );

    if (error != CL_SUCCESS) {
        char log[16384];

        clGetProgramBuildInfo(
            program, device,
            CL_PROGRAM_BUILD_LOG,
            sizeof(log), log, nullptr
        );

        std::cerr << log << '\n';
        check(error);
    }

    cl_kernel kernel = clCreateKernel(
        program, "square", &error
    );

    check(error);

    int data[] = {1, 2, 3, 4, 5, 6, 7, 8};

    cl_mem buffer = clCreateBuffer(
        context,
        CL_MEM_READ_WRITE | CL_MEM_COPY_HOST_PTR,
        sizeof(data),
        data,
        &error
    );

    check(error);

    check(clSetKernelArg(
        kernel, 0,
        sizeof(cl_mem), &buffer
    ));

    size_t global_size = 8;

    check(clEnqueueNDRangeKernel(
        queue, kernel, 1,
        nullptr, &global_size,
        nullptr, 0, nullptr, nullptr
    ));

    check(clEnqueueReadBuffer(
        queue, buffer, CL_TRUE,
        0, sizeof(data), data,
        0, nullptr, nullptr
    ));

    std::cout << "Wyniki GPU: ";

    bool correct = true;

    for (int i = 0; i < 8; ++i) {
        std::cout << data[i] << " ";

        if (data[i] != (i + 1) * (i + 1)) {
            correct = false;
        }
    }

    std::cout << '\n';

    clReleaseMemObject(buffer);
    clReleaseKernel(kernel);
    clReleaseProgram(program);
    clReleaseCommandQueue(queue);
    clReleaseContext(context);

    std::cout << "Test OpenCL: "
              << (correct ? "PASS" : "FAIL")
              << '\n';

    return correct ? 0 : 1;
}
