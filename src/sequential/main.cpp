#include "../common/manifest.hpp"

#include <exception>
#include <iostream>
#include <string>

void print_usage(const char* program)
{
    std::cerr
        << "Uzycie:\n"
        << "  " << program
        << " create <katalog> <manifest.json>\n"
        << "  " << program
        << " verify <katalog> <manifest.json>\n";
}

int main(int argc, char* argv[])
{
    if (argc != 4) {
        print_usage(argv[0]);
        return 1;
    }

    const std::string mode = argv[1];
    const std::string directory = argv[2];
    const std::string manifest_path = argv[3];

    try {

        if (mode == "create") {

            const auto manifest =
                build_manifest(directory);

            save_manifest_json(
                manifest,
                manifest_path
            );

            std::cout
                << "Manifest utworzony poprawnie.\n";

            std::cout
                << "Liczba plikow: "
                << manifest.size()
                << '\n';

            std::cout
                << "Zapisano do: "
                << manifest_path
                << '\n';

        }
        else if (mode == "verify") {

            const auto manifest =
                load_manifest_json(manifest_path);

            const VerificationResult result =
                verify_manifest(
                    directory,
                    manifest
                );

            std::cout << "\n=== PODSUMOWANIE ===\n";

            std::cout
                << "OK:        "
                << result.ok
                << '\n';

            std::cout
                << "Modified:  "
                << result.modified
                << '\n';

            std::cout
                << "Missing:   "
                << result.missing
                << '\n';

            std::cout
                << "New:       "
                << result.added
                << '\n';
        }
        else {
            std::cerr
                << "Nieznany tryb: "
                << mode
                << '\n';

            print_usage(argv[0]);
            return 1;
        }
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
