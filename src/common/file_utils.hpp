#ifndef FILE_UTILS_HPP
#define FILE_UTILS_HPP

#include <cstdint>
#include <string>

struct FileHashResult
{
    uint64_t size;
    std::string sha256;
};

FileHashResult hash_file_sha256(
    const std::string& path,
    std::size_t buffer_size = 64 * 1024
);

#endif
