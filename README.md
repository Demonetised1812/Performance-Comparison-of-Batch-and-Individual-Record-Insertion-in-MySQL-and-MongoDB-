# Batch vs Individual Record Insertion in MySQL and MongoDB

This repository contains the code, data and results for our SEG2102 Database Management Systems final assessment (Sunway University, September 2026 session).

We measured how long MySQL and MongoDB take to insert 100, 1,000, 10,000 and 100,000 customer records, one record at a time and in batches of up to 1,000.

**Start here:** open [`insertion_benchmark.ipynb`](insertion_benchmark.ipynb). It recalculates every result in our report from the raw data and can also run the benchmark on your own computer.

**Authors:** Chu Zheng Yao (25010018), Aman Bin Basheer (24141491), Loke Zhi Han (23065162)

## Main results

Mean time in seconds over five runs:

| Records | MySQL individual | MySQL batch | MongoDB individual | MongoDB batch |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 0.147934 | 0.006376 | 0.101796 | 0.003058 |
| 1,000 | 1.567553 | 0.033209 | 1.019478 | 0.010018 |
| 10,000 | 15.891146 | 0.226535 | 8.770610 | 0.087320 |
| 100,000 | 140.196208 | 1.958202 | 92.042138 | 0.752304 |

![Mean execution time by dataset size](figures/fig2_execution_time.png)

## Repository structure

```text
.
├── README.md                          This guide
├── requirements.txt                   Python packages to install
├── insertion_benchmark.ipynb          Main notebook: benchmark, analysis, checks and charts
├── database_insertion_benchmark.py    Benchmark code, used by the notebook
├── benchmark_results/
│   └── 20261224_174803_8cebb367/      The run used in our report
│       ├── customers.csv              Generated dataset (100,000 records)
│       ├── raw_results.csv            All 80 measured runs
│       ├── summary_results.csv        Statistics for each test case
│       └── experiment_settings.json   Versions and database settings
├── figures/                           Charts created by the notebook
└── screenshots/                       Evidence of the original run, in order
```

Keep the notebook, the script and `benchmark_results/` together, because the notebook loads both.

## Setup

You need Python 3.11 or newer. We used Python 3.14.0.

1. Download the repository (**Code > Download ZIP**, then extract it) or clone it:

   ```bash
   git clone https://github.com/Demonetised1812/Performance-Comparison-of-Batch-and-Individual-Record-Insertion-in-MySQL-and-MongoDB-.git
   ```

2. Open a terminal in the repository's main folder and install the packages:

   ```bash
   python -m pip install -r requirements.txt
   ```

## Option A: check our results (no database needed)

1. Start Jupyter from the main folder:

   ```bash
   python -m notebook insertion_benchmark.ipynb
   ```

   You can also open the file in VS Code with the Python and Jupyter extensions.

2. Leave `RUN_MODE = "off"` in Section 1.
3. Choose **Run > Run All Cells**.

The last cell should print `ALL CHECKS PASSED`. This takes a few seconds.

## Option B: run the benchmark yourself

You also need these servers running on your computer:

| Server | Version we used | Default port |
| --- | --- | --- |
| MySQL Server | 8.0.44 | 3306 |
| MongoDB Community Server | 9.0.9 | 27017 |

1. Check that both are running. On Windows, use PowerShell:

   ```powershell
   Get-Service *mysql*, *mongo*
   ```

2. In Section 1 of the notebook, set `RUN_MODE`:

   | Value | What it runs | Time |
   | --- | --- | --- |
   | `"quick"` | 100 records, 4 test cases, 1 run each | Seconds |
   | `"full"` | 16 test cases, 5 measured runs each, plus 16 warm-ups | About 27 minutes on our PC |

3. Run all cells and type your MySQL password when asked. It is hidden and is not saved. Never write it in a cell.

You do not need to create any databases or tables. Each run creates its own database and its own results folder, and never overwrites our results.

Your times will differ from ours because they depend on your computer. Batch insertion should still be faster than individual insertion.

### Run without the notebook

```bash
python database_insertion_benchmark.py --quick
python database_insertion_benchmark.py --repeats 5
```

Without `--repeats`, the script uses 10 repetitions, not the 5 used in our report.

### Different login or port

The defaults are MySQL user `root` on `127.0.0.1:3306`, and MongoDB on `127.0.0.1:27017` without a login. To change them, set `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD` or `MONGO_URI` as environment variables before starting Jupyter.

## How the benchmark works

- Both databases receive the same records, generated with random seed 42.
- The table or collection is recreated before every run.
- Only the insertions are timed, using `time.perf_counter()`.
- After each run, the records are counted to confirm that all of them were inserted.
- The order of the test cases is shuffled in every round (seed 2026).
- MySQL commits each statement (`autocommit` on, `innodb_flush_log_at_trx_commit=1`, `sync_binlog=1`).
- MongoDB confirms each write after journaling (`w=1`, `j=true`).

The script records the MySQL flush settings but does not change them.

## Where each report item comes from

| Report item | Notebook section |
| --- | --- |
| Table II, experimental setup (software and database settings) | 2 |
| Table III, sample records | 3 |
| Table IV, test cases | 4 |
| Table A.I, all measured runs | 6 |
| Equations 1 to 5, Tables V, VI and VII | 7 |
| Check that the results match the report | 8 |
| Figs. 2 and 3 | 9 |
| Table VIII, comparison with prior study | 10 |

## Troubleshooting

| Problem | What to do |
| --- | --- |
| `ModuleNotFoundError` | Run `python -m pip install -r requirements.txt`, and select the same Python as the notebook kernel |
| `FileNotFoundError` in Section 1 | Open the notebook from the repository's main folder |
| `Access denied for user 'root'` | Run the cell again and re-enter the MySQL password |
| `Can't connect to MySQL server` | Start the MySQL service and check port 3306 |
| `ServerSelectionTimeoutError` | Start the MongoDB service and check port 27017 |

## Clean up

Live runs leave databases named `insertion_bench_<date>_<time>_<id>` in both servers so you can inspect them. Delete them in MySQL Workbench and MongoDB Compass when you are done. A run that fails to connect also leaves a folder in `benchmark_results/` containing only `customers.csv`, which you can delete.
