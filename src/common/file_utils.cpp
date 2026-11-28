#include "file_utils.hpp"
#include "sha256.hpp"
#include <fstream>
#include <stdexcept>
#include <vector>

FileHashResult hash_file_sha256(
    const std::string& path,
    std::size_t buffer_size
)
{
    std::ifstream file(path, std::ios::binary);

    if (!file) {
        throw std::runtime_error(
            "Nie mozna otworzyc pliku: " + path
        );
    }

    SHA256 sha;

    std::vector<uint8_t> buffer(buffer_size);

    uint64_t total_size = 0;

    while (file) {
        file.read(
            reinterpret_cast<char*>(buffer.data()),
            static_cast<std::streamsize>(buffer.size())
        );

        const std::streamsize bytes_read = file.gcount();

        if (bytes_read > 0) {
            sha.update(
                buffer.data(),
                static_cast<std::size_t>(bytes_read)
            );

            total_size +=
                static_cast<uint64_t>(bytes_read);
        }
    }

    return {
        total_size,
        sha.final()
    };
}
