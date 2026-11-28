#ifndef SHA256_HPP
#define SHA256_HPP

#include <cstddef>
#include <cstdint>
#include <string>

class SHA256
{
public:
    SHA256();

    void update(const uint8_t* data, std::size_t length);
    std::string final();

private:
    void transform(const uint8_t block[64]);

    uint32_t state_[8];
    uint8_t buffer_[64];
    std::size_t buffer_size_;
    uint64_t total_size_;
};

#endif
