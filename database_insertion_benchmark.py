import argparse
import csv
import getpass
import json
import os
import platform
import random
import statistics
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

FIELDS = ('customer_id', 'name', 'email', 'age', 'city', 'balance_cents')
INSERT = ('INSERT INTO customers (customer_id, name, email, age, city, balance_cents) '
          'VALUES (%s, %s, %s, %s, %s, %s)')
CREATE = '''CREATE TABLE customers (
    customer_id INT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,
    age INT NOT NULL,
    city VARCHAR(60) NOT NULL,
    balance_cents INT NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4'''


def generate_customers(n):
    rng = random.Random(42)
    cities = ['Kuala Lumpur', 'Johor Bahru', 'Penang', 'Ipoh', 'Melaka']
    return [(i, f'Customer {i}', f'customer{i}@example.com',
             rng.randint(18, 65), rng.choice(cities), rng.randint(0, 1000000))
            for i in range(1, n + 1)]


def make_cases(sizes):
    return [(f'TC{i:02d}', db, method, n)
            for i, (n, db, method) in enumerate(
                ((n, db, method) for n in sizes for db in ('MySQL', 'MongoDB')
                 for method in ('Individual', 'Batch')), 1)]


def mysql_test(cursor, rows, method, batch_size):
    # Reset and prepare data before the measured region.
    cursor.execute('DROP TABLE IF EXISTS customers')
    cursor.execute(CREATE)
    batches = ([rows[i:i + batch_size] for i in range(0, len(rows), batch_size)]
               if method == 'Batch' else None)
    start = time.perf_counter()
    if method == 'Individual':
        for row in rows:
            cursor.execute(INSERT, row)  # autocommit: one transaction per statement
    else:
        for batch in batches:
            cursor.executemany(INSERT, batch)  # multi-row INSERT per batch
    elapsed = time.perf_counter() - start
    cursor.execute('SELECT COUNT(*) FROM customers')
    count = cursor.fetchone()[0]
    return elapsed, count


def mongo_test(db, docs, method, batch_size):
    # Reset only our freshly created benchmark collection, outside the timer.
    db.drop_collection('customers')
    collection = db.create_collection('customers')
    batches = ([docs[i:i + batch_size] for i in range(0, len(docs), batch_size)]
               if method == 'Batch' else None)
    start = time.perf_counter()
    if method == 'Individual':
        for doc in docs:
            collection.insert_one(doc)
    else:
        for batch in batches:
            collection.insert_many(batch, ordered=True)
    elapsed = time.perf_counter() - start
    count = collection.count_documents({})
    return elapsed, count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', nargs='+', type=int, default=[100, 1000, 10000, 100000])
    parser.add_argument('--repeats', type=int, default=10)
    parser.add_argument('--batch-size', type=int, default=1000)
    parser.add_argument('--warmups', type=int, default=1)
    parser.add_argument('--quick', action='store_true', help='Smoke test: 100 records, 1 measured run, no warmups')
    args = parser.parse_args()
    if args.quick:
        args.sizes, args.repeats, args.warmups = [100], 1, 0
    if (min(args.sizes) < 1 or args.repeats < 1 or args.batch_size < 1
            or args.warmups < 0 or len(set(args.sizes)) != len(args.sizes)):
        parser.error('Sizes, repeats and batch size must be positive; sizes must be unique; warmups >= 0.')
    args.sizes.sort()

    import mysql.connector
    import pymongo
    from pymongo import MongoClient
    from pymongo.write_concern import WriteConcern

    # Defaults for a local installation. Set environment variables to override.
    mysql_host = os.getenv('MYSQL_HOST', '127.0.0.1')
    mysql_port = int(os.getenv('MYSQL_PORT', '3306'))
    mysql_user = os.getenv('MYSQL_USER', 'root')
    mysql_password = os.getenv('MYSQL_PASSWORD')
    if mysql_password is None:
        mysql_password = getpass.getpass(f'MySQL password for {mysql_user} (Enter if blank): ')
    mongo_uri = os.getenv('MONGO_URI', 'mongodb://127.0.0.1:27017/')

    run_id = datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + uuid4().hex[:8]
    database_name = 'insertion_bench_' + run_id
    out = Path('benchmark_results') / run_id
    out.mkdir(parents=True, exist_ok=False)
    rows = generate_customers(max(args.sizes))
    with (out / 'customers.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        writer.writerows(rows)
    docs = [{'_id': r[0], **dict(zip(FIELDS[1:], r[1:]))} for r in rows]
    # Precompute all prefixes outside the measured region.
    datasets = {n: (rows[:n], docs[:n]) for n in args.sizes}
    cases = make_cases(args.sizes)
    rng = random.Random(2026)
    raw_fields = ['test_id', 'database', 'method', 'records', 'batch_size',
                  'run', 'execution_time_seconds', 'records_inserted', 'throughput_records_per_second']
    raw = []
    conn = None
    cursor = None
    client = None
    try:
        conn = mysql.connector.connect(host=mysql_host, port=mysql_port, user=mysql_user,
                                       password=mysql_password, autocommit=True, connection_timeout=10)
        cursor = conn.cursor()
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=10000, retryWrites=False)
        client.admin.command('ping')
        mongo_version = client.server_info()['version']
        cursor.execute('SELECT VERSION(), @@GLOBAL.innodb_flush_log_at_trx_commit, @@GLOBAL.sync_binlog, @@GLOBAL.log_bin')
        mysql_version, flush_setting, sync_binlog, log_bin = cursor.fetchone()
        if int(flush_setting) != 1:
            print('WARNING: MySQL innodb_flush_log_at_trx_commit is not 1. Durability differs; document this or configure before final tests.')
        if int(log_bin) and int(sync_binlog) != 1:
            print('WARNING: MySQL binary logging is enabled but sync_binlog is not 1. Document this setting.')
        cursor.execute(f'CREATE DATABASE `{database_name}` CHARACTER SET utf8mb4')
        cursor.execute(f'USE `{database_name}`')
        # No existing user collection is reused. A journaled acknowledgement is requested.
        mongo_db = client.get_database(database_name, write_concern=WriteConcern(w=1, j=True))
        metadata = {'database_name': database_name, 'dataset_sizes': args.sizes,
                    'repeats': args.repeats, 'warmups_per_case': args.warmups,
                    'max_batch_size': args.batch_size, 'dataset_seed': 42, 'order_seed': 2026,
                    'mysql_version': mysql_version, 'mongo_version': mongo_version,
                    'mysql_autocommit': True, 'mysql_innodb_flush_log_at_trx_commit': flush_setting,
                    'mysql_sync_binlog': sync_binlog, 'mysql_log_bin': log_bin,
                    'mongo_write_concern': {'w': 1, 'j': True}, 'mongo_retry_writes': False,
                    'mysql_connector_version': mysql.connector.__version__,
                    'pymongo_version': pymongo.version, 'python_version': platform.python_version(),
                    'os': platform.platform(), 'machine': platform.machine(),
                    'logical_cpu_count': os.cpu_count(), 'timer': 'time.perf_counter',
                    'note': 'One client, sequential writes. Fresh table/collection per trial. Timing includes driver work and acknowledged writes, excludes setup and count verification.'}
        (out / 'experiment_settings.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
        print(f'Benchmark database: {database_name}')
        print(f'Output folder: {out.resolve()}')
        print(f'{len(cases)} cases x {args.repeats} measured runs; {len(cases)*args.warmups} warm-ups.')
        with (out / 'raw_results.csv').open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=raw_fields)
            writer.writeheader()
            f.flush()
            # Each round contains every case once, in reproducibly shuffled order.
            for round_number in range(1 - args.warmups, args.repeats + 1):
                order = cases.copy()
                rng.shuffle(order)
                for test_id, db, method, n in order:
                    sql_rows, mongo_docs = datasets[n]
                    if db == 'MySQL':
                        elapsed, count = mysql_test(cursor, sql_rows, method, args.batch_size)
                    else:
                        elapsed, count = mongo_test(mongo_db, mongo_docs, method, args.batch_size)
                    if count != n:
                        raise RuntimeError(f'{test_id}: Expected {n} records, got {count}. Run invalid.')
                    if round_number <= 0:
                        print(f'{test_id} warm-up: {db} {method}, {n:,} records, {elapsed:.6f} s')
                        continue
                    result = dict(test_id=test_id, database=db, method=method, records=n,
                                  batch_size=1 if method == 'Individual' else min(n, args.batch_size),
                                  run=round_number, execution_time_seconds=elapsed,
                                  records_inserted=count, throughput_records_per_second=count / elapsed)
                    raw.append(result)
                    writer.writerow(result)
                    f.flush()
                    print(f'{test_id} run {round_number}/{args.repeats}: {db} {method}, {n:,} records, {elapsed:.6f} s')
        summary_fields = ['test_id', 'database', 'method', 'records', 'batch_size', 'runs',
                          'average_time_seconds', 'sample_stddev_seconds', 'min_time_seconds',
                          'max_time_seconds', 'overall_throughput_records_per_second',
                          'time_reduction_vs_individual_percent']
        individual_means = {}
        for test_id, db, method, n in cases:
            if method == 'Individual':
                individual_means[db, n] = statistics.mean(r['execution_time_seconds'] for r in raw if r['test_id'] == test_id)
        with (out / 'summary_results.csv').open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=summary_fields)
            writer.writeheader()
            for test_id, db, method, n in cases:
                results = [r for r in raw if r['test_id'] == test_id]
                times = [r['execution_time_seconds'] for r in results]
                mean = statistics.mean(times)
                writer.writerow(dict(test_id=test_id, database=db, method=method, records=n,
                                     batch_size=results[0]['batch_size'], runs=len(times),
                                     average_time_seconds=mean,
                                     sample_stddev_seconds=statistics.stdev(times) if len(times)>1 else '',
                                     min_time_seconds=min(times), max_time_seconds=max(times),
                                     overall_throughput_records_per_second=sum(r['records_inserted'] for r in results)/sum(times),
                                     time_reduction_vs_individual_percent=(1-mean/individual_means[db,n])*100 if method=='Batch' else ''))
        print(f'Finished. Open {out / "summary_results.csv"} in Excel.')
        print('The last trial in each database remains available for inspection in Workbench/Compass.')
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()
        if client is not None:
            client.close()


if __name__ == '__main__':
    main()
