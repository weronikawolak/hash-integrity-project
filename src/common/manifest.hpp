#ifndef MANIFEST_HPP
#define MANIFEST_HPP

#include <cstdint>
#include <string>
#include <vector>

struct ManifestEntry
{
    std::string path;
    uint64_t size;
    std::string sha256;
};

struct VerificationResult
{
    int ok = 0;
    int modified = 0;
    int missing = 0;
    int added = 0;
};

std::vector<ManifestEntry> build_manifest(
    const std::string& root_directory
);

void save_manifest_json(
    const std::vector<ManifestEntry>& entries,
    const std::string& output_path
);

std::vector<ManifestEntry> load_manifest_json(
    const std::string& manifest_path
);

VerificationResult verify_manifest(
    const std::string& root_directory,
    const std::vector<ManifestEntry>& manifest
);

#endif
