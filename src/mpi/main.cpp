#include "../common/file_utils.hpp"
#include "../common/manifest.hpp"

#include <mpi.h>

#include <algorithm>
#include <filesystem>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace fs = std::filesystem;

std::string serialize_paths(
    const std::vector<std::string>& paths
)
{
    std::ostringstream out;

    for (const auto& path : paths) {
        out << path << '\n';
    }

    return out.str();
}

std::vector<std::string> deserialize_paths(
    const std::string& data
)
{
    std::vector<std::string> paths;

    std::istringstream input(data);
    std::string line;

    while (std::getline(input, line)) {
        if (!line.empty()) {
            paths.push_back(line);
        }
    }

    return paths;
}

std::string serialize_results(
    const std::vector<ManifestEntry>& entries
)
{
    std::ostringstream out;

    for (const auto& e : entries) {
        out
            << e.path
            << '\t'
            << e.size
            << '\t'
            << e.sha256
            << '\n';
    }

    return out.str();
}

std::vector<ManifestEntry> deserialize_results(
    const std::string& data
)
{
    std::vector<ManifestEntry> entries;

    std::istringstream input(data);
    std::string line;

    while (std::getline(input, line)) {

        if (line.empty()) {
            continue;
        }

        std::istringstream row(line);

        std::string path;
        std::string size_text;
        std::string hash;

        std::getline(row, path, '\t');
        std::getline(row, size_text, '\t');
        std::getline(row, hash);

        entries.push_back({
            path,
            static_cast<uint64_t>(
                std::stoull(size_text)
            ),
            hash
        });
    }

    return entries;
}

int main(int argc, char* argv[])
{
    MPI_Init(&argc, &argv);

    int rank = 0;
    int world_size = 0;

    MPI_Comm_rank(
        MPI_COMM_WORLD,
        &rank
    );

    MPI_Comm_size(
        MPI_COMM_WORLD,
        &world_size
    );

    if (argc != 4) {

        if (rank == 0) {
            std::cerr
                << "Uzycie:\n"
                << "  mpirun -np N "
                << argv[0]
                << " create <katalog> <manifest.json>\n";
        }

        MPI_Finalize();
        return 1;
    }

    const std::string mode = argv[1];
    const std::string directory = argv[2];
    const std::string manifest_path = argv[3];

    if (mode != "create") {

        if (rank == 0) {
            std::cerr
                << "Wersja MPI obsluguje tryb create.\n";
        }

        MPI_Finalize();
        return 1;
    }

    try {

        std::vector<std::string> relative_paths;

        if (rank == 0) {

            fs::path root =
                fs::absolute(directory);

            if (!fs::exists(root) ||
                !fs::is_directory(root)) {

                throw std::runtime_error(
                    "Nieprawidlowy katalog."
                );
            }

            for (const auto& entry :
                 fs::recursive_directory_iterator(root)) {

                if (entry.is_regular_file()) {

                    relative_paths.push_back(
                        fs::relative(
                            entry.path(),
                            root
                        ).generic_string()
                    );
                }
            }

            std::sort(
                relative_paths.begin(),
                relative_paths.end()
            );
        }

        std::string serialized_paths;

        if (rank == 0) {
            serialized_paths =
                serialize_paths(relative_paths);
        }

        int path_data_size =
            static_cast<int>(
                serialized_paths.size()
            );

        MPI_Bcast(
            &path_data_size,
            1,
            MPI_INT,
            0,
            MPI_COMM_WORLD
        );

        if (rank != 0) {
            serialized_paths.resize(
                path_data_size
            );
        }

        if (path_data_size > 0) {

            MPI_Bcast(
                serialized_paths.data(),
                path_data_size,
                MPI_CHAR,
                0,
                MPI_COMM_WORLD
            );
        }

        if (rank != 0) {
            relative_paths =
                deserialize_paths(
                    serialized_paths
                );
        }

        MPI_Barrier(MPI_COMM_WORLD);

        const double total_start =
            MPI_Wtime();

        const double compute_start =
            MPI_Wtime();

        std::vector<ManifestEntry>
            local_results;

        fs::path root =
            fs::absolute(directory);

        for (
            std::size_t i = rank;
            i < relative_paths.size();
            i += world_size
        ) {

            const std::string& relative =
                relative_paths[i];

            const fs::path full_path =
                root / relative;

            const FileHashResult hash =
                hash_file_sha256(
                    full_path.string()
                );

            local_results.push_back({
                relative,
                hash.size,
                hash.sha256
            });
        }

        const double compute_end =
            MPI_Wtime();

        const double local_compute =
            compute_end - compute_start;

        double max_compute = 0.0;

        MPI_Reduce(
            &local_compute,
            &max_compute,
            1,
            MPI_DOUBLE,
            MPI_MAX,
            0,
            MPI_COMM_WORLD
        );

        const std::string local_data =
            serialize_results(
                local_results
            );

        const int local_size =
            static_cast<int>(
                local_data.size()
            );

        std::vector<int> sizes;

        if (rank == 0) {
            sizes.resize(world_size);
        }

        MPI_Gather(
            &local_size,
            1,
            MPI_INT,
            rank == 0
                ? sizes.data()
                : nullptr,
            1,
            MPI_INT,
            0,
            MPI_COMM_WORLD
        );

        std::vector<int> offsets;
        std::vector<char> gathered_data;

        if (rank == 0) {

            offsets.resize(world_size);

            int total_size = 0;

            for (int i = 0;
                 i < world_size;
                 ++i) {

                offsets[i] = total_size;
                total_size += sizes[i];
            }

            gathered_data.resize(
                total_size
            );
        }

        MPI_Gatherv(
            local_data.data(),
            local_size,
            MPI_CHAR,

            rank == 0
                ? gathered_data.data()
                : nullptr,

            rank == 0
                ? sizes.data()
                : nullptr,

            rank == 0
                ? offsets.data()
                : nullptr,

            MPI_CHAR,
            0,
            MPI_COMM_WORLD
        );

        if (rank == 0) {

            std::vector<ManifestEntry>
                complete_manifest;

            for (int process = 0;
                 process < world_size;
                 ++process) {

                const std::string part(
                    gathered_data.data()
                        + offsets[process],
                    sizes[process]
                );

                auto entries =
                    deserialize_results(part);

                complete_manifest.insert(
                    complete_manifest.end(),
                    entries.begin(),
                    entries.end()
                );
            }

            std::sort(
                complete_manifest.begin(),
                complete_manifest.end(),
                [](
                    const ManifestEntry& a,
                    const ManifestEntry& b
                ) {
                    return a.path < b.path;
                }
            );

            save_manifest_json(
                complete_manifest,
                manifest_path
            );

            const double total_end =
                MPI_Wtime();

            std::cout
                << "Manifest MPI utworzony poprawnie.\n";

            std::cout
                << "Pliki: "
                << complete_manifest.size()
                << '\n';

            std::cout
                << "Procesy: "
                << world_size
                << '\n';

            std::cout
                << "Czas obliczen: "
                << max_compute
                << " s\n";

            std::cout
                << "Czas calkowity: "
                << (total_end - total_start)
                << " s\n";
        }
    }
    catch (const std::exception& e) {

        std::cerr
            << "Rank "
            << rank
            << " blad: "
            << e.what()
            << '\n';

        MPI_Abort(
            MPI_COMM_WORLD,
            1
        );
    }

    MPI_Finalize();

    return 0;
}
