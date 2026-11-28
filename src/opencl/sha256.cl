__constant uint K[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5,
    0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
    0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
    0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3,
    0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5,
    0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
};

inline uint rotr(uint x, uint n)
{
    return (x >> n) | (x << (32 - n));
}

inline void transform(
    __private uint* state,
    __private uchar* block
)
{
    uint w[16];

    for (int i = 0; i < 16; ++i) {
        int j = i * 4;

        w[i] =
            ((uint)block[j] << 24) |
            ((uint)block[j + 1] << 16) |
            ((uint)block[j + 2] << 8) |
            ((uint)block[j + 3]);
    }

    uint a = state[0];
    uint b = state[1];
    uint c = state[2];
    uint d = state[3];
    uint e = state[4];
    uint f = state[5];
    uint g = state[6];
    uint h = state[7];

    for (int i = 0; i < 64; ++i) {

        if (i >= 16) {

            uint x = w[(i - 15) & 15];
            uint y = w[(i - 2) & 15];

            uint s0 =
                rotr(x, 7) ^
                rotr(x, 18) ^
                (x >> 3);

            uint s1 =
                rotr(y, 17) ^
                rotr(y, 19) ^
                (y >> 10);

            w[i & 15] =
                w[(i - 16) & 15] +
                s0 +
                w[(i - 7) & 15] +
                s1;
        }


        uint S1 =
            rotr(e, 6) ^
            rotr(e, 11) ^
            rotr(e, 25);

        uint ch =
            (e & f) ^ ((~e) & g);

        uint temp1 =
            h + S1 + ch + K[i] + w[i & 15];

        uint S0 =
            rotr(a, 2) ^
            rotr(a, 13) ^
            rotr(a, 22);

        uint maj =
            (a & b) ^ (a & c) ^ (b & c);

        uint temp2 = S0 + maj;

        h = g;
        g = f;
        f = e;
        e = d + temp1;
        d = c;
        c = b;
        b = a;
        a = temp1 + temp2;
    }

    state[0] += a;
    state[1] += b;
    state[2] += c;
    state[3] += d;
    state[4] += e;
    state[5] += f;
    state[6] += g;
    state[7] += h;
}

__kernel void sha256_batch(
    __global const uchar* data,
    __global const ulong* offsets,
    __global const ulong* lengths,
    __global uchar* hashes,
    const uint count
)
{
    size_t id = get_global_id(0);

    if (id >= count)
        return;

    ulong offset = offsets[id];
    ulong length = lengths[id];

    uint state[8] = {
        0x6a09e667,
        0xbb67ae85,
        0x3c6ef372,
        0xa54ff53a,
        0x510e527f,
        0x9b05688c,
        0x1f83d9ab,
        0x5be0cd19
    };

    uchar block[64];

    ulong full_blocks = length / 64;
    ulong remainder = length % 64;

    for (ulong b = 0; b < full_blocks; ++b) {

        for (int j = 0; j < 64; ++j) {
            block[j] = data[offset + b * 64 + j];
        }

        transform(state, block);
    }

    for (int j = 0; j < 64; ++j)
        block[j] = 0;

    for (ulong j = 0; j < remainder; ++j) {
        block[j] =
            data[offset + full_blocks * 64 + j];
    }

    block[remainder] = 0x80;

    if (remainder >= 56) {

        transform(state, block);

        for (int j = 0; j < 64; ++j)
            block[j] = 0;
    }

    ulong bit_length = length * 8;

    for (int j = 0; j < 8; ++j) {
        block[63 - j] =
            (uchar)(bit_length >> (j * 8));
    }

    transform(state, block);

    for (int i = 0; i < 8; ++i) {

        hashes[id * 32 + i * 4] =
            (uchar)(state[i] >> 24);

        hashes[id * 32 + i * 4 + 1] =
            (uchar)(state[i] >> 16);

        hashes[id * 32 + i * 4 + 2] =
            (uchar)(state[i] >> 8);

        hashes[id * 32 + i * 4 + 3] =
            (uchar)state[i];
    }
}
