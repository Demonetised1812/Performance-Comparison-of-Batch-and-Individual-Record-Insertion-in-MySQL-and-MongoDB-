# MySQL and MongoDB Insertion Benchmark

## 1. Overview

This Python program compares the performance of individual and batch record insertion in MySQL and MongoDB. It generates synthetic customer records and measures insertion time, throughput and performance consistency across different dataset sizes.

## 2. Requirements

- Python 3
- MySQL Server (8.0.44 used in the study)
- MongoDB Community Server (9.0.9 used in the study)
- MySQL Connector/Python and PyMongo

Install the Python libraries using the terminal:

```bash
python -m pip install mysql-connector-python pymongo
```

## 3. How to Run

1. Make sure both MySQL and MongoDB servers are running locally. MySQL uses port `3306` and MongoDB uses port `27017` by default. On Windows, check their status in PowerShell:

   ```powershell
   Get-Service *mysql*, *mongo*
   ```

2. Open the folder containing `database_insertion_benchmark.py` in VS Code or a terminal. No databases, tables or collections need to be created manually.

3. Run a quick test to check both database connections:

   ```bash
   python database_insertion_benchmark.py --quick
   ```

4. Enter your MySQL root password when prompted. The password will not appear as you type. The program assumes a local MongoDB installation without authentication by default.

5. Run the full experiment with five repetitions per test case, matching the research report:

   ```bash
   python database_insertion_benchmark.py --repeats 5
   ```

   The experiment performs 80 measured runs and 16 unmeasured warm-up runs. Keep both database servers running until it finishes. MySQL Workbench and MongoDB Compass do not need to remain open.

## 4. What the Program Does

- Generates the same synthetic customer data for both databases.
- Tests 100, 1,000, 10,000 and 100,000 records using four insertion configurations: MySQL individual, MySQL batch, MongoDB individual and MongoDB batch.
- Uses a maximum batch size of 1,000 records.
- Creates uniquely named benchmark databases and resets only their test table or collection before each trial.
- Measures insertion execution time using `time.perf_counter()`, excluding data generation, database setup and record-count verification.
- Verifies that the expected number of records was inserted after each run.
- Calculates average execution time, sample standard deviation, throughput and batch time reduction.

## 5. Output Files

Results are saved in a new subfolder inside `benchmark_results/` for each execution.

| File | Description |
| --- | --- |
| `customers.csv` | Generated customer dataset |
| `raw_results.csv` | Individual measured test results |
| `summary_results.csv` | Calculated performance statistics for each test case |
| `experiment_settings.json` | Database versions, test settings and system information |

Open `summary_results.csv` in Excel to analyse the results and create graphs. The last trial in each benchmark database remains available for inspection.

## 6. Optional Commands

```bash
# Run with the default 10 repetitions
python database_insertion_benchmark.py

# Run with three repetitions
python database_insertion_benchmark.py --repeats 3

# Display all available options
python database_insertion_benchmark.py --help
```

For consistent results, use the same computer and database configuration throughout the experiment and avoid running resource-intensive applications during testing.
