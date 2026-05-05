# SWE-bench Analyzer

A program that reports the effectiveness of LLM models on projects from the SWE-bench dataset.
Effectiveness is measured as the number of passing tests per project, for each model
and for each difficulty level.

## Data Sources

### Task Data (SWE-bench_Verified)
Dataset publicly available on HuggingFace:
https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified

Format: Parquet (~21 MB). Key columns:
- `instance_id` — unique task identifier
- `repo` — repository (project), e.g. `django/django`
- `difficulty` — task difficulty level

### Model Results (SWE-bench/experiments)
Data from GitHub repository: https://github.com/SWE-bench/experiments

Downloaded as a ZIP archive (~15.6 MB):
https://github.com/SWE-bench/experiments/archive/refs/heads/main.zip

Structure: `evaluation/verified/<model_name>/results/results.json`

Each `results.json` file contains a list of resolved tasks under the `"resolved"` key,
e.g.:
```json
{
  "resolved": [
    "pytest-dev__pytest-5809",
    "django__django-16569"
  ]
}
```

### Joining the Data
The `instance_id` field from the Parquet dataset corresponds to the identifiers
in the `"resolved"` list in the JSON files.

## How It Works

1. Downloads the Parquet file from HuggingFace (only on first run)
2. Downloads and extracts the ZIP archive from GitHub (only on first run)
3. For each model, loads the list of resolved tasks from `results.json`
4. Joins results with task data on `instance_id`
5. Counts passing tests per project (`repo`) and per difficulty level (`difficulty`)
6. Generates a report and saves results to CSV/JSON files

## Requirements

- Python 3.8+
- Internet connection (on first run)

Required libraries are installed automatically:
- `pandas >= 2.0.0`
- `pyarrow`
- `requests`

## Usage

```bash
python main.py
```

## Generated File Structure

```
swe_bench_data/
├── swe_bench_tasks.parquet          # task data from HuggingFace
├── experiments.zip                  # archive from GitHub
├── experiments-main/                # extracted model results
├── swe_bench_results.csv            # full analysis results
├── model_difficulty_matrix.csv      # model vs difficulty matrix
├── model_repo_matrix_top20.csv      # model vs repository matrix (top 20)
└── summary_stats.json               # summary statistics
```

## Output

### Console Report
- Overall model ranking (number of resolved tasks)
- Effectiveness per difficulty level
- Top 10 repositories with the most resolved tasks
- Best models per repository

### Output Files
- `swe_bench_results.csv` — results per model / repo / difficulty
- `model_difficulty_matrix.csv` — pivot: models vs difficulty levels
- `model_repo_matrix_top20.csv` — pivot: models vs top 20 repositories
- `summary_stats.json` — number of models, tasks, average effectiveness, etc.

## Notes

- Data is downloaded only once. On subsequent runs, the script uses local files.
- To force re-download, delete the relevant files from the `swe_bench_data/` directory.
