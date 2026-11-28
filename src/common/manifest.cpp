#include "manifest.hpp"
#include "file_utils.hpp"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <stdexcept>

namespace fs = std::filesystem;
using json = nlohmann::json;

std::vector<ManifestEntry> build_manifest(
    const std::string& root_directory
)
{
    fs::path root = fs::absolute(root_directory);

    if (!fs::exists(root)) {
        throw std::runtime_error(
            "Katalog nie istnieje: " + root_directory
        );
    }

    if (!fs::is_directory(root)) {
        throw std::runtime_error(
            "Podana sciezka nie jest katalogiem: " +
            root_directory
        );
    }

    std::vector<fs::path> files;

    for (const auto& entry :
         fs::recursive_directory_iterator(root)) {

        if (entry.is_regular_file()) {
            files.push_back(entry.path());
        }
    }

    std::sort(files.begin(), files.end());

    std::vector<ManifestEntry> manifest;

    for (const auto& file_path : files) {

        const FileHashResult hash_result =
            hash_file_sha256(file_path.string());

        const fs::path relative =
            fs::relative(file_path, root);

        manifest.push_back({
            relative.generic_string(),
            hash_result.size,
            hash_result.sha256
        });
    }

    return manifest;
}

void save_manifest_json(
    const std::vector<ManifestEntry>& entries,
    const std::string& output_path
)
{
    json j;

    j["algorithm"] = "SHA-256";
    j["files"] = json::array();

    for (const auto& entry : entries) {
        j["files"].push_back({
            {"path", entry.path},
            {"size", entry.size},
            {"sha256", entry.sha256}
        });
    }

    std::ofstream out(output_path);

    if (!out) {
        throw std::runtime_error(
            "Nie mozna zapisac manifestu: " +
            output_path
        );
    }

    out << j.dump(2) << '\n';
}

std::vector<ManifestEntry> load_manifest_json(
    const std::string& manifest_path
)
{
    std::ifstream input(manifest_path);

    if (!input) {
        throw std::runtime_error(
            "Nie mozna otworzyc manifestu: " +
            manifest_path
        );
    }

    json j;
    input >> j;

    if (!j.contains("algorithm") ||
        j["algorithm"] != "SHA-256") {

        throw std::runtime_error(
            "Nieobslugiwany algorytm manifestu."
        );
    }

    if (!j.contains("files") ||
        !j["files"].is_array()) {

        throw std::runtime_error(
            "Nieprawidlowy format manifestu."
        );
    }

    std::vector<ManifestEntry> entries;

    for (const auto& item : j["files"]) {

        entries.push_back({
            item.at("path").get<std::string>(),
            item.at("size").get<uint64_t>(),
            item.at("sha256").get<std::string>()
        });
    }

    return entries;
}

VerificationResult verify_manifest(
    const std::string& root_directory,
    const std::vector<ManifestEntry>& manifest
)
{
    fs::path root = fs::absolute(root_directory);

    if (!fs::exists(root) ||
        !fs::is_directory(root)) {

        throw std::runtime_error(
            "Nieprawidlowy katalog: " +
            root_directory
        );
    }

    VerificationResult result;

    std::map<std::string, ManifestEntry> expected;

    for (const auto& entry : manifest) {
        expected[entry.path] = entry;
    }

    std::set<std::string> current_files;

    for (const auto& entry :
         fs::recursive_directory_iterator(root)) {

        if (!entry.is_regular_file()) {
            continue;
        }

        const std::string relative =
            fs::relative(entry.path(), root)
                .generic_string();

        current_files.insert(relative);
    }

    for (const auto& [path, expected_entry] :
         expected) {

        const fs::path full_path = root / path;

        if (!fs::exists(full_path)) {

            std::cout
                << "[MISSING]  "
                << path
                << '\n';

            ++result.missing;
            continue;
        }

        const FileHashResult actual =
            hash_file_sha256(full_path.string());

        if (actual.size != expected_entry.size ||
            actual.sha256 != expected_entry.sha256) {

            std::cout
                << "[MODIFIED] "
                << path
                << '\n';

            ++result.modified;
        }
        else {

            std::cout
                << "[OK]       "
                << path
                << '\n';

            ++result.ok;
        }
    }

    for (const auto& path : current_files) {

        if (expected.find(path) ==
            expected.end()) {

            std::cout
                << "[NEW]      "
                << path
                << '\n';

            ++result.added;
        }
    }

    return result;
}
