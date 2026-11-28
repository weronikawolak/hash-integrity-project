#include "../common/file_utils.hpp"
#include "../common/manifest.hpp"

#include <omp.h>

#include <algorithm>
#include <exception>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

namespace fs = std::filesystem;

std::vector<ManifestEntry> build_manifest_openmp(
    const std::string& root_directory,
    int threads,
    const std::string& schedule_type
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

    std::vector<ManifestEntry> manifest(files.size());

    omp_set_num_threads(threads);

    if (schedule_type == "static") {
        omp_set_schedule(omp_sched_static, 0);
    }
    else if (schedule_type == "dynamic") {
        omp_set_schedule(omp_sched_dynamic, 1);
    }
    else {
        throw std::runtime_error(
            "Schedule musi byc static albo dynamic."
        );
    }

    #pragma omp parallel for schedule(runtime)
    for (long long i = 0;
         i < static_cast<long long>(files.size());
         ++i) {

        const auto hash_result =
            hash_file_sha256(files[i].string());

        const auto relative =
            fs::relative(files[i], root);

        manifest[i] = {
            relative.generic_string(),
            hash_result.size,
            hash_result.sha256
        };
    }

    return manifest;
}

int main(int argc, char* argv[])
{
    if (argc != 6) {
        std::cerr
            << "Uzycie:\n"
            << "  "
            << argv[0]
            << " create <katalog> <manifest.json> "
            << "<threads> <static|dynamic>\n";

        return 1;
    }

    const std::string mode = argv[1];
    const std::string directory = argv[2];
    const std::string manifest_path = argv[3];

    const int threads = std::stoi(argv[4]);
    const std::string schedule_type = argv[5];

    if (mode != "create") {
        std::cerr
            << "Na tym etapie wersja OpenMP "
            << "obsluguje tryb create.\n";

        return 1;
    }

    try {
        const double start = omp_get_wtime();

        const auto manifest =
            build_manifest_openmp(
                directory,
                threads,
                schedule_type
            );

        const double end_hashing = omp_get_wtime();

        save_manifest_json(
            manifest,
            manifest_path
        );

        const double end_total = omp_get_wtime();

        std::cout << "Manifest utworzony poprawnie.\n";
        std::cout << "Pliki: " << manifest.size() << '\n';
        std::cout << "Watki: " << threads << '\n';
        std::cout << "Schedule: " << schedule_type << '\n';

        std::cout
            << "Czas obliczen: "
            << (end_hashing - start)
            << " s\n";

        std::cout
            << "Czas calkowity: "
            << (end_total - start)
            << " s\n";
    }
    catch (const std::exception& e) {
        std::cerr
            << "Blad: "
            << e.what()
            << '\n';

        return 1;
    }

    return 0;
}
