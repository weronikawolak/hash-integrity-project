# C09 – Sumy kryptograficzne i weryfikacja zbioru plików

## Cel projektu

Celem projektu jest implementacja i porównanie sekwencyjnych oraz równoległych metod obliczania
sum kryptograficznych SHA-256 dla zbiorów plików.

Program umożliwia tworzenie manifestów JSON oraz wykrywanie zmian w integralności danych.

## Implementacje

- Sequential – wersja referencyjna.
- OpenMP – harmonogram statyczny i dynamiczny.
- MPI – cykliczny podział plików pomiędzy procesy.
- OpenCL – równoległe obliczenia na GPU.

Algorytm SHA-256 został zaimplementowany samodzielnie zarówno dla CPU, jak i GPU.

## Dodatkowy zakres projektu

W ramach projektu dwuosobowego zaimplementowano grupowanie plików według rozmiaru przed przekazaniem
ich do GPU.

Dodatkowo zoptymalizowano kernel SHA-256 poprzez zastąpienie tablicy 64-elementowej buforem
cyklicznym o 16 elementach.

## Środowisko testowe

- Ubuntu 24.04 LTS (WSL2)
- Intel Core i5-8265U
- 4 rdzenie fizyczne, 8 procesorów logicznych
- Intel UHD Graphics 620
- OpenCL 3.0 NEO
- GCC 13.3.0
- CMake 3.28.3
- Open MPI 4.1.6
- Python 3

## Instalacja zależności

    sudo apt update
    sudo apt install -y build-essential cmake \
        libopenmpi-dev openmpi-bin \
        nlohmann-json3-dev \
        ocl-icd-opencl-dev opencl-headers \
        clinfo python3 python3-matplotlib python3-numpy

Wersja OpenCL wymaga dodatkowo działającego sterownika OpenCL zgodnego z urządzeniem GPU.

Dostępność urządzenia można sprawdzić poleceniem:

    clinfo -l

## Kompilacja

W katalogu głównym projektu:

    cmake -S . -B build
    cmake --build build -j4

## Tworzenie manifestu

### Sequential

    ./build/hashcheck create datasets/test_set results/seq.json

### OpenMP static

    ./build/hashcheck_omp create datasets/test_set results/omp_static.json 8 static

### OpenMP dynamic

    ./build/hashcheck_omp create datasets/test_set results/omp_dynamic.json 8 dynamic

### MPI

    mpirun --use-hwthread-cpus --bind-to none -np 4 \
        ./build/hashcheck_mpi create datasets/test_set results/mpi.json

### OpenCL

    ./build/hashcheck_opencl create datasets/test_set results/gpu.json 128 32 original

Argumenty OpenCL:

- 128 – maksymalny rozmiar batcha w MiB.
- 32 – rozmiar lokalnej grupy roboczej.
- original – kolejność wynikająca ze ścieżek plików.
- grouped – grupowanie według rozmiaru.

## Weryfikacja integralności

Wbudowana weryfikacja sekwencyjna:

    ./build/hashcheck verify datasets/test_set results/seq.json

Wspólny moduł weryfikacji:

    python3 scripts/verify_parallel.py sequential datasets/test_set results/seq.json

    python3 scripts/verify_parallel.py openmp datasets/test_set results/seq.json --workers 8 --schedule dynamic

    python3 scripts/verify_parallel.py mpi datasets/test_set results/seq.json --workers 4

    python3 scripts/verify_parallel.py opencl datasets/test_set results/seq.json --batch 128 --local 32

Moduł wykorzystuje wybraną implementację do obliczenia sum SHA-256, a następnie porównuje manifesty.

Statusy:

- OK – plik niezmieniony.
- MODIFIED – zmieniony rozmiar lub suma SHA-256.
- MISSING – brak pliku.
- NEW – nowy plik.

Kody zakończenia wspólnego modułu:

- 0 – brak zmian.
- 1 – błąd wykonania.
- 2 – wykryto naruszenie integralności.

## Testy poprawności

    ./build/opencl_test

    ./build/opencl_sha256_test

    python3 scripts/test_final.py

Wszystkie 28 końcowych testów funkcjonalnych zakończyły się poprawnie.

## Zbiory danych

| Dataset | Liczba plików | Rozmiar MiB |
|---|---:|---:|
| small | 2000 | 64.35 |
| medium | 200 | 229.65 |
| large | 10 | 352.92 |
| mixed | 2210 | 646.92 |
| shuffled | 2210 | 646.92 |

Dataset shuffled zawiera te same dane co mixed, ale w pseudolosowej kolejności.

## Benchmarki

    python3 scripts/benchmark_openmp.py
    python3 scripts/benchmark_mpi.py
    python3 scripts/opencl_tuning.py
    python3 scripts/benchmark_final.py
    python3 scripts/benchmark_verify.py

Końcowa metodologia obejmuje jedną rozgrzewkę i pięć właściwych pomiarów dla każdej konfiguracji.

Manifesty są automatycznie porównywane z wynikami referencyjnymi w benchmarkach końcowych.

Przed ponownym wykonaniem benchmarków należy zabezpieczyć dotychczasowe pliki wynikowe CSV.

## Analiza wyników

    python3 scripts/analyze_final.py
    python3 scripts/analyze_verify.py
    python3 scripts/plot_results.py

Wykresy zapisywane są w results/plots
w formatach PNG i PDF.

## Najważniejsze wyniki

- 290/290 końcowych pomiarów tworzenia manifestów
  zakończonych poprawnie.
- 25/25 pomiarów pełnej weryfikacji zakończonych poprawnie.
- 28/28 końcowych testów funkcjonalnych zakończonych poprawnie.
- OpenMP dynamic osiągnęło przyspieszenie
  pełnej weryfikacji około 3.315 razy.
- Grupowanie plików na GPU skróciło czas
  przetwarzania datasetu shuffled o 37.49%.

## Ograniczenia

Standard SHA-256 wymaga sekwencyjnego przetwarzania kolejnych bloków pojedynczej wiadomości.

Zrównoleglenie realizowane jest przede wszystkim na poziomie niezależnych plików.

Wersja OpenCL wymaga, aby pojedynczy plik mieścił się w ustalonym limicie batcha.

MPI testowano lokalnie na jednej maszynie, z wykorzystaniem wspólnego systemu plików.

Porównywanie manifestów w module verify_parallel.py odbywa się sekwencyjnie, natomiast obliczanie sum
wykorzystuje wybraną technologię równoległą.

Czas upload OpenCL obejmuje tworzenie i inicjalizację buforów, a nie wyłącznie fizyczny transfer danych.

Manifest referencyjny powinien być przechowywany w zaufanej lokalizacji.

## Struktura projektu

    src/common/       - wspólne komponenty
    src/sequential/   - wersja sekwencyjna
    src/openmp/       - implementacja OpenMP
    src/mpi/          - implementacja MPI
    src/opencl/       - implementacja GPU
    scripts/          - testy i benchmarki
    datasets/         - zbiory danych
    tests/            - pliki testowe
    results/          - wyniki pomiarów
    results/plots/    - wykresy


## Odtwarzanie zbiorów benchmarkowych

UWAGA: generowanie datasetu benchmarkowego może
zastąpić wcześniej utworzone dane.

    python3 scripts/generate_dataset.py
    python3 scripts/generate_shuffled.py

Po wygenerowaniu danych należy utworzyć
nowe manifesty referencyjne.

    ./build/hashcheck create datasets/benchmark results/manifest_seq_benchmark.json

    ./build/hashcheck create datasets/benchmark/small results/reference_small.json

    ./build/hashcheck create datasets/benchmark/medium results/reference_medium.json

    ./build/hashcheck create datasets/benchmark/large results/reference_large.json

    ./build/hashcheck create datasets/shuffled results/reference_shuffled.json

Rozmiary plików i ich kolejność wynikają z ustalonego ziarna generatora. Zawartość generowanych plików
może różnić się między kolejnymi generacjami.

Dataset shuffled wykorzystuje dowiązania twarde. Nie należy modyfikować jego plików niezależnie
od datasetu benchmark.

## Dodatkowe wykresy wymagane w C09

    python3 scripts/plot_requirements.py

Wykresy przedstawiają pliki/s, GB/s oraz koszty poszczególnych etapów przetwarzania GPU.

## Dodatkowe ograniczenia implementacyjne

Nazwy plików zawierające tabulatory lub znaki nowej linii nie są objęte gwarantowaną obsługą MPI,
ponieważ zastosowano tekstową serializację rekordów.

Manifest SHA-256 umożliwia kontrolę integralności, ale sam w sobie nie zapewnia autentyczności danych.
