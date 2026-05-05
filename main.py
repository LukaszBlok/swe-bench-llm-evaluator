"""
Mechanizm raportujący skuteczność modeli LLM na projektach SWE-bench.
"""

import subprocess
import sys


def install_and_setup():
    """Instaluje i konfiguruje wymagane pakiety."""
    print("Sprawdzanie i instalacja wymaganych bibliotek...")

    # Lista pakietów
    packages = [
        ('pandas', '2.0.0'),  # Minimum wersja dla lepszej kompatybilności
        ('pyarrow', None),
        ('requests', None)
    ]

    for package, min_version in packages:
        try:
            __import__(package)
            print(f"  {package}: OK")
        except ImportError:
            print(f"  Instaluję {package}...")
            if min_version:
                subprocess.check_call([sys.executable, "-m", "pip", "install", f"{package}>={min_version}"])
            else:
                subprocess.check_call([sys.executable, "-m", "pip", "install", package])
            print(f"  {package}: zainstalowany")


# Uruchom setup
install_and_setup()

# Teraz importuj
import pandas as pd
import json
import os
import requests
import zipfile
from pathlib import Path


class SWEBenchAnalyzer:
    """Klasa do analizy skuteczności modeli LLM na zbiorze SWE-bench."""

    def __init__(self, data_dir: str = "./swe_bench_data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.tasks_df = None
        self.model_results = {}

    def download_tasks_data(self):
        """Pobiera dane zadań z HuggingFace."""
        print("\nPobieranie danych zadań z HuggingFace...")

        parquet_file = self.data_dir / "swe_bench_tasks.parquet"

        if not parquet_file.exists():
            url = "https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/resolve/main/data/test-00000-of-00001.parquet"
            print(f"Pobieranie z {url}...")

            response = requests.get(url, stream=True)
            response.raise_for_status()

            with open(parquet_file, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            print(f"Pobrano {parquet_file}")
        else:
            print(f"Plik już istnieje: {parquet_file}")

        # Wczytaj do DataFrame z obsługą błędów
        try:
            self.tasks_df = pd.read_parquet(parquet_file, engine='pyarrow')
        except Exception as e:
            print(f"Błąd przy użyciu pyarrow: {e}")
            print("Próbuję fastparquet...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "fastparquet"])
                self.tasks_df = pd.read_parquet(parquet_file, engine='fastparquet')
            except Exception as e2:
                print(f"Błąd: {e2}")
                print("\nAby naprawić ten problem, wykonaj:")
                print("  python -m pip install --upgrade pandas pyarrow")
                print("Lub:")
                print("  python -m pip uninstall pyarrow pandas")
                print("  python -m pip install pandas pyarrow")
                raise

        print(f"Wczytano {len(self.tasks_df)} zadań")
        print(f"Kolumny: {list(self.tasks_df.columns)}")

        if 'repo' in self.tasks_df.columns:
            print(f"Liczba unikalnych repozytoriów: {self.tasks_df['repo'].nunique()}")
        if 'difficulty' in self.tasks_df.columns:
            print(f"Poziomy trudności: {self.tasks_df['difficulty'].value_counts().to_dict()}")

        return self.tasks_df

    def download_experiments_data(self):
        """Pobiera dane wyników modeli z GitHub."""
        print("\nPobieranie danych eksperymentów z GitHub...")

        zip_path = self.data_dir / "experiments.zip"
        extract_path = self.data_dir / "experiments"

        if not zip_path.exists():
            url = "https://github.com/SWE-bench/experiments/archive/refs/heads/main.zip"
            print(f"Pobieranie z {url}...")
            response = requests.get(url, stream=True)
            response.raise_for_status()

            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0

            with open(zip_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total_size > 0:
                        progress = (downloaded / total_size) * 100
                        print(f"\rPostęp: {progress:.1f}%", end='', flush=True)
            print(f"\nPobrano {zip_path}")
        else:
            print(f"Plik ZIP już istnieje: {zip_path}")

        if not extract_path.exists():
            print("Rozpakowywanie...")
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(self.data_dir)
            print(f"Rozpakowano do {extract_path}")
        else:
            print(f"Dane już rozpakowane: {extract_path}")

        # Znajdź właściwy katalog główny (może być experiments-main lub inny)
        possible_paths = [
            self.data_dir / "experiments-main",
            self.data_dir / "experiments",
            self.data_dir / "SWE-bench-experiments-main",
        ]

        # Sprawdź też wszystkie podkatalogi
        if self.data_dir.exists():
            for item in self.data_dir.iterdir():
                if item.is_dir() and 'experiment' in item.name.lower():
                    possible_paths.append(item)

        # Znajdź pierwszy który ma evaluation/verified
        for path in possible_paths:
            eval_path = path / "evaluation" / "verified"
            if eval_path.exists():
                print(f"Znaleziono katalog danych: {path}")
                return path

        # Jeśli nie znaleziono, wyświetl dostępne katalogi
        print("\nOSTRZEŻENIE: Nie znaleziono katalogu evaluation/verified")
        print("Dostępne katalogi w", self.data_dir)
        for item in self.data_dir.iterdir():
            if item.is_dir():
                print(f"  - {item.name}")

        return extract_path / "experiments-main"

    def load_model_results(self, experiments_path: Path):
        """Wczytuje wyniki wszystkich modeli."""
        print("\nWczytywanie wyników modeli...")

        eval_path = experiments_path / "evaluation" / "verified"

        if not eval_path.exists():
            print(f"OSTRZEŻENIE: Nie znaleziono katalogu: {eval_path}")
            print("\nSprawdzam alternatywne ścieżki...")

            # Spróbuj znaleźć katalog evaluation gdziekolwiek
            for root, dirs, files in os.walk(self.data_dir):
                if 'evaluation' in dirs:
                    alt_path = Path(root) / 'evaluation' / 'verified'
                    if alt_path.exists():
                        print(f"Znaleziono: {alt_path}")
                        eval_path = alt_path
                        break

            if not eval_path.exists():
                print("\nNie można znaleźć wyników modeli.")
                print("Sprawdź czy plik ZIP został poprawnie rozpakowany.")
                return {}

        model_dirs = [d for d in eval_path.iterdir() if d.is_dir()]
        print(f"Znaleziono {len(model_dirs)} katalogów modeli")

        for model_dir in model_dirs:
            model_name = model_dir.name
            results_file = model_dir / "results" / "results.json"

            if results_file.exists():
                try:
                    with open(results_file, 'r') as f:
                        data = json.load(f)
                        resolved = data.get('resolved', [])
                        self.model_results[model_name] = resolved
                        print(f"  {model_name}: {len(resolved)} rozwiązanych zadań")
                except Exception as e:
                    print(f"  Błąd przy {model_name}: {e}")

        if self.model_results:
            print(f"\nWczytano wyniki {len(self.model_results)} modeli")
        else:
            print("\nOSTRZEŻENIE: Nie znaleziono żadnych wyników modeli!")

        return self.model_results

    def calculate_effectiveness(self) -> pd.DataFrame:
        """Oblicza skuteczność modeli per projekt i poziom trudności."""
        print("\nObliczanie skuteczności...")

        if self.tasks_df is None or not self.model_results:
            raise ValueError("Najpierw załaduj dane!")

        results_list = []

        for model_name, resolved_ids in self.model_results.items():
            resolved_tasks = self.tasks_df[
                self.tasks_df['instance_id'].isin(resolved_ids)
            ]

            # Grupuj po repo i trudności
            if 'repo' in self.tasks_df.columns and 'difficulty' in self.tasks_df.columns:
                grouped = resolved_tasks.groupby(['repo', 'difficulty']).size().reset_index(name='passed_tests')

                for _, row in grouped.iterrows():
                    results_list.append({
                        'model': model_name,
                        'repository': row['repo'],
                        'difficulty': row['difficulty'],
                        'passed_tests': row['passed_tests']
                    })

            # Sumy per model per difficulty
            if 'difficulty' in self.tasks_df.columns:
                diff_grouped = resolved_tasks.groupby('difficulty').size().reset_index(name='passed_tests')
                for _, row in diff_grouped.iterrows():
                    results_list.append({
                        'model': model_name,
                        'repository': 'TOTAL',
                        'difficulty': row['difficulty'],
                        'passed_tests': row['passed_tests']
                    })

            # Sumy per model per repo
            if 'repo' in self.tasks_df.columns:
                repo_grouped = resolved_tasks.groupby('repo').size().reset_index(name='passed_tests')
                for _, row in repo_grouped.iterrows():
                    results_list.append({
                        'model': model_name,
                        'repository': row['repo'],
                        'difficulty': 'ALL',
                        'passed_tests': row['passed_tests']
                    })

            # Suma całkowita per model
            results_list.append({
                'model': model_name,
                'repository': 'TOTAL',
                'difficulty': 'ALL',
                'passed_tests': len(resolved_ids)
            })

        results_df = pd.DataFrame(results_list)
        print(f"Wygenerowano {len(results_df)} wpisów raportu")

        return results_df

    def generate_report(self, results_df: pd.DataFrame):
        """Generuje szczegółowy raport."""
        print("\n" + "=" * 80)
        print("RAPORT SKUTECZNOŚCI MODELI LLM NA SWE-BENCH")
        print("=" * 80)

        # 1. Ranking ogólny modeli
        print("\nRANKING OGÓLNY MODELI (suma rozwiązanych zadań):")
        print("-" * 80)
        total_by_model = results_df[
            (results_df['repository'] == 'TOTAL') &
            (results_df['difficulty'] == 'ALL')
            ].sort_values('passed_tests', ascending=False)

        for i, row in total_by_model.iterrows():
            print(f"{row['model']:60s} {row['passed_tests']:5d} zadań")

        # 2. Skuteczność per poziom trudności
        if 'difficulty' in results_df.columns:
            print("\nSKUTECZNOŚĆ PER POZIOM TRUDNOŚCI:")
            print("-" * 80)

            difficulty_summary = results_df[
                (results_df['difficulty'] != 'ALL') & (results_df['repository'] == 'TOTAL')
                ].pivot_table(
                index='model',
                columns='difficulty',
                values='passed_tests',
                fill_value=0,
                aggfunc='sum'
            ).astype(int)

            difficulty_summary['TOTAL'] = difficulty_summary.sum(axis=1)
            difficulty_summary = difficulty_summary.sort_values('TOTAL', ascending=False)

            print(difficulty_summary.to_string())

        # 3. Top repozytoria
        print("\nTOP 10 REPOZYTORIÓW (najwięcej rozwiązanych zadań):")
        print("-" * 80)

        repo_summary = results_df[
            (results_df['repository'] != 'TOTAL') & (results_df['difficulty'] == 'ALL')
            ].groupby('repository')['passed_tests'].sum().sort_values(ascending=False).head(10)

        for repo, count in repo_summary.items():
            print(f"{repo:50s} {count:5d} zadań")

        # 4. Najlepsze modele per repozytorium
        print("\nNAJLEPSZE MODELE PER REPOZYTORIUM (top 5 repozytoriów):")
        print("-" * 80)

        top_repos = repo_summary.head(5).index
        for repo in top_repos:
            repo_data = results_df[
                (results_df['repository'] == repo) &
                (results_df['difficulty'] == 'ALL')
                ].sort_values('passed_tests', ascending=False).head(3)

            print(f"\n{repo}:")
            for _, row in repo_data.iterrows():
                print(f"  {row['model']:55s} {row['passed_tests']:3d} zadań")

    def save_results(self, results_df: pd.DataFrame, output_file: str = "swe_bench_results.csv"):
        """Zapisuje wyniki do pliku CSV."""
        output_path = self.data_dir / output_file
        results_df.to_csv(output_path, index=False)
        print(f"\nWyniki zapisane do: {output_path}")
        return output_path

    def create_summary_visualizations(self, results_df: pd.DataFrame):
        """Tworzy podsumowania i wizualizacje danych."""
        print("\nTworzenie podsumowań...")

        # Macierz model vs trudność
        if 'difficulty' in results_df.columns:
            pivot_difficulty = results_df[
                (results_df['difficulty'] != 'ALL') & (results_df['repository'] == 'TOTAL')
                ].pivot_table(
                index='model',
                columns='difficulty',
                values='passed_tests',
                fill_value=0,
                aggfunc='sum'
            ).astype(int)

            diff_file = self.data_dir / "model_difficulty_matrix.csv"
            pivot_difficulty.to_csv(diff_file)
            print(f"  Macierz model vs trudność: {diff_file}")

        # Macierz model vs repo (top 20)
        top_repos = results_df[
            (results_df['repository'] != 'TOTAL') & (results_df['difficulty'] == 'ALL')
            ].groupby('repository')['passed_tests'].sum().nlargest(20).index

        pivot_repo = results_df[
            (results_df['repository'].isin(top_repos)) & (results_df['difficulty'] == 'ALL')
            ].pivot_table(
            index='model',
            columns='repository',
            values='passed_tests',
            fill_value=0,
            aggfunc='sum'
        ).astype(int)

        repo_file = self.data_dir / "model_repo_matrix_top20.csv"
        pivot_repo.to_csv(repo_file)
        print(f"  Macierz model vs repo (top 20): {repo_file}")

        # Statystyki podstawowe
        total_results = results_df[
            (results_df['repository'] == 'TOTAL') &
            (results_df['difficulty'] == 'ALL')
            ]

        stats = {
            'total_models': len(self.model_results),
            'total_tasks': len(self.tasks_df) if self.tasks_df is not None else 0,
            'total_solved': int(total_results['passed_tests'].sum()),
            'avg_per_model': float(total_results['passed_tests'].mean()),
            'max_per_model': int(total_results['passed_tests'].max()),
            'min_per_model': int(total_results['passed_tests'].min()),
        }

        stats_file = self.data_dir / "summary_stats.json"
        with open(stats_file, 'w') as f:
            json.dump(stats, f, indent=2)
        print(f"  Statystyki: {stats_file}")

        return stats


def main():
    """Główna funkcja uruchamiająca analizę."""
    print("\n" + "=" * 80)
    print("START ANALIZY SWE-BENCH")
    print("=" * 80)

    analyzer = SWEBenchAnalyzer()

    # 1. Pobierz dane zadań
    analyzer.download_tasks_data()

    if analyzer.tasks_df is None:
        print("\nBŁĄD: Nie udało się wczytać danych zadań")
        return

    # 2. Pobierz dane eksperymentów
    experiments_path = analyzer.download_experiments_data()

    # 3. Wczytaj wyniki modeli
    analyzer.load_model_results(experiments_path)

    if not analyzer.model_results:
        print("\n" + "=" * 80)
        print("OSTRZEŻENIE: Brak wyników modeli do analizy")
        print("=" * 80)
        print("\nMożliwe przyczyny:")
        print("1. Plik ZIP nie został poprawnie pobrany")
        print("2. Struktura katalogów jest inna niż oczekiwana")
        print("\nRozwiązanie:")
        print("1. Usuń swe_bench_data/experiments.zip")
        print("2. Uruchom skrypt ponownie")
        print("\nLub pobierz ręcznie:")
        print("https://github.com/SWE-bench/experiments/archive/refs/heads/main.zip")
        return

    # 4. Oblicz skuteczność
    results_df = analyzer.calculate_effectiveness()

    # 5. Generuj raport
    analyzer.generate_report(results_df)

    # 6. Zapisz wyniki
    analyzer.save_results(results_df)

    # 7. Stwórz dodatkowe podsumowania
    stats = analyzer.create_summary_visualizations(results_df)

    print("\n" + "=" * 80)
    print("ANALIZA ZAKOŃCZONA POMYŚLNIE!")
    print("=" * 80)
    print(f"Przeanalizowano {stats['total_models']} modeli na {stats['total_tasks']} zadaniach")
    print(f"Średnia skuteczność: {stats['avg_per_model']:.1f} zadań na model")
    print(f"Najlepszy wynik: {stats['max_per_model']} zadań")
    print(f"\nWyniki dostępne w katalogu: {analyzer.data_dir}")


if __name__ == "__main__":
    main()