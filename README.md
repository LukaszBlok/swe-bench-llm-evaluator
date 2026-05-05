# SWE-bench Analyzer

Program raportujacy skutecznosc modeli LLM na projektach ze zbioru danych SWE-bench.
Skutecznosc jest mierzona jako liczba przechodzacych testow per projekt, dla kazdego modelu
i dla kazdego poziomu trudnosci.

## Zrodla danych

### Dane zadan (SWE-bench_Verified)
Dataset dostepny publicznie na HuggingFace:
https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified

Format: Parquet (~21 MB). Istotne kolumny:
- `instance_id` — unikalny identyfikator zadania
- `repo` — repozytorium (projekt), np. `django/django`
- `difficulty` — poziom trudnosci zadania

### Wyniki modeli (SWE-bench/experiments)
Dane z repozytorium GitHub: https://github.com/SWE-bench/experiments

Pobierane jako archiwum ZIP (~15,6 MB):
https://github.com/SWE-bench/experiments/archive/refs/heads/main.zip

Struktura: `evaluation/verified/<nazwa_modelu>/results/results.json`

Kazdy plik `results.json` zawiera liste rozwiazanych zadan w kluczu `"resolved"`,
np.:
```json
{
  "resolved": [
    "pytest-dev__pytest-5809",
    "django__django-16569"
  ]
}
```

### Laczenie danych
Pole `instance_id` z datasetu Parquet odpowiada identyfikatorom z listy `"resolved"` w plikach JSON.

## Dzialanie programu

1. Pobiera plik Parquet z HuggingFace (tylko przy pierwszym uruchomieniu)
2. Pobiera i rozpakowuje archiwum ZIP z GitHub (tylko przy pierwszym uruchomieniu)
3. Dla kazdego modelu wczytuje liste rozwiazanych zadan z `results.json`
4. Laczy wyniki z danymi zadan po `instance_id`
5. Zlicza przechodzace testy per projekt (`repo`) i per poziom trudnosci (`difficulty`)
6. Generuje raport i zapisuje wyniki do plikow CSV/JSON

## Wymagania

- Python 3.8+
- Polaczenie z internetem (przy pierwszym uruchomieniu)

Wymagane biblioteki instalowane sa automatycznie:
- `pandas >= 2.0.0`
- `pyarrow`
- `requests`

## Uruchomienie

```bash
python main.py
```

## Struktura generowanych plikow

```
swe_bench_data/
├── swe_bench_tasks.parquet          # dane zadan z HuggingFace
├── experiments.zip                  # archiwum z GitHub
├── experiments-main/                # rozpakowane wyniki modeli
├── swe_bench_results.csv            # pelne wyniki analizy
├── model_difficulty_matrix.csv      # macierz model vs poziom trudnosci
├── model_repo_matrix_top20.csv      # macierz model vs repozytorium (top 20)
└── summary_stats.json               # statystyki podsumowujace
```

## Dane wyjsciowe

### Raport w konsoli
- Ranking ogolny modeli (liczba rozwiazanych zadan)
- Skutecznosc per poziom trudnosci
- Top 10 repozytoriow z najwieksza liczba rozwiazanych zadan
- Najlepsze modele per repozytorium

### Pliki wynikowe
- `swe_bench_results.csv` — wyniki per model / repo / trudnosc
- `model_difficulty_matrix.csv` — pivot: modele vs poziomy trudnosci
- `model_repo_matrix_top20.csv` — pivot: modele vs top 20 repozytoriow
- `summary_stats.json` — liczba modeli, zadan, srednia skutecznosc itp.

## Uwagi

- Dane pobierane sa tylko raz. Przy kolejnych uruchomieniach skrypt korzysta z lokalnych plikow.
- Aby wymusic ponowne pobranie, nalezy usunac odpowiednie pliki z katalogu `swe_bench_data/`.
