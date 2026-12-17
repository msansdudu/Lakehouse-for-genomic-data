import argparse
import gzip
import time
from pathlib import Path

import psycopg

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data" / "raw"

DB_DSN = "dbname=vkr_genomics"

FILES = [
    DATA_DIR / "NA12877.vcf.gz",
    DATA_DIR / "NA12878.vcf.gz",
]

DATASET = "platinum_genomes"
REFERENCE_BUILD = "GRCh37"

def nullable(value):
    """Преобразование отсутствующего значения VCF в NULL."""
    return None if value == "." else value

def copy_batch(cur, records, genotypes):
    """Массовая загрузка одного пакета данных."""

    with cur.copy("""
        COPY vcf_records (
            record_id, file_id, record_no,
            chromosome, position, vcf_id,
            ref, alt, qual, filter, info, format
        ) FROM STDIN
    """) as copy:
        for row in records:
            copy.write_row(row)

    with cur.copy("""
        COPY genotypes (
            record_id, sample_id, gt, sample_data
        ) FROM STDIN
    """) as copy:
        for row in genotypes:
            copy.write_row(row)

def load_file(cur, path, file_id, sample_ids,
              limit=None, batch_size=10000):

    start = time.perf_counter()

    cur.execute("""
        INSERT INTO vcf_files (
            file_id, file_name, dataset, reference_build
        )
        VALUES (%s, %s, %s, %s)
    """, (file_id, path.name, DATASET, REFERENCE_BUILD))

    records = []
    genotypes = []

    file_sample_ids = None
    record_no = 0
    genotype_count = 0

    with gzip.open(path, "rt", encoding="utf-8") as file:

        for line in file:

            # Заголовок используем только для имён образцов.
            if line.startswith("#CHROM"):
                header = line.rstrip("\r\n").split("\t")
                sample_names = header[9:]
                file_sample_ids = []

                for name in sample_names:
                    if name not in sample_ids:
                        sample_id = len(sample_ids) + 1
                        sample_ids[name] = sample_id

                        cur.execute("""
                            INSERT INTO samples (
                                sample_id, sample_name
                            )
                            VALUES (%s, %s)
                        """, (sample_id, name))

                    file_sample_ids.append(sample_ids[name])

                continue

            # Остальные строки заголовка пропускаем.
            if line.startswith("#"):
                continue

            if not line.strip():
                continue

            if limit is not None and record_no >= limit:
                break

            fields = line.rstrip("\r\n").split("\t")

            if file_sample_ids is None:
                raise ValueError("VCF header not found")

            expected = 9 + len(file_sample_ids)

            if len(fields) != expected:
                raise ValueError(
                    f"{path.name}: unexpected column count "
                    f"at record {record_no + 1}"
                )

            record_no += 1

            # Уникальный и воспроизводимый ID записи.
            if record_no >= 10**12:
                raise ValueError("Record number overflow")

            record_id = file_id * 10**12 + record_no

            chrom, pos, vcf_id, ref, alt, qual, \
                filt, info, fmt = fields[:9]

            records.append((
                record_id,
                file_id,
                record_no,
                chrom,
                int(pos),
                nullable(vcf_id),
                ref,
                alt,
                None if qual == "." else float(qual),
                filt,
                info,
                nullable(fmt),
            ))

            format_keys = fmt.split(":")

            gt_index = (
                format_keys.index("GT")
                if "GT" in format_keys
                else None
            )

            for sample_id, sample_data in zip(
                file_sample_ids, fields[9:]
            ):
                values = sample_data.split(":")

                gt = (
                    values[gt_index]
                    if gt_index is not None
                    and gt_index < len(values)
                    else None
                )

                genotypes.append((
                    record_id,
                    sample_id,
                    gt,
                    sample_data,
                ))

                genotype_count += 1

            # Ограничиваем размер пакета и расход RAM.
            if (
                len(records) >= batch_size
                or len(genotypes) >= batch_size * 10
            ):
                copy_batch(cur, records, genotypes)
                records.clear()
                genotypes.clear()

                if record_no % 100000 == 0:
                    print(
                        f"{path.name}: "
                        f"{record_no:,} records processed",
                        flush=True,
                    )

        # Загружаем остаток последнего пакета.
        if records:
            copy_batch(cur, records, genotypes)

    elapsed = time.perf_counter() - start

    print(f"\nFile: {path.name}")
    print(f"VCF records: {record_no:,}")
    print(f"Genotypes: {genotype_count:,}")
    print(f"Processing time: {elapsed:.2f} s\n")

    return record_no, genotype_count

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of records per file",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=10000,
    )

    parser.add_argument(
        "--reset",
        action="store_true",
        help="Clear existing data before loading",
    )

    args = parser.parse_args()

    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")

    if args.batch_size <= 0:
        parser.error("--batch-size must be positive")

    start = time.perf_counter()

    total_records = 0
    total_genotypes = 0
    sample_ids = {}

    with psycopg.connect(DB_DSN) as conn:
        with conn.cursor() as cur:

            if args.reset:
                cur.execute("""
                    TRUNCATE TABLE
                        genotypes,
                        vcf_records,
                        samples,
                        vcf_files
                """)
            else:
                cur.execute("""
                    SELECT EXISTS (
                        SELECT 1 FROM vcf_files
                    )
                """)

                if cur.fetchone()[0]:
                    raise RuntimeError(
                        "Database is not empty. "
                        "Use --reset to reload data."
                    )

            for file_id, path in enumerate(FILES, start=1):

                records, genotypes = load_file(
                    cur,
                    path,
                    file_id,
                    sample_ids,
                    limit=args.limit,
                    batch_size=args.batch_size,
                )

                total_records += records
                total_genotypes += genotypes

        conn.commit()

    elapsed = time.perf_counter() - start

    print("=" * 50)
    print("Loading completed successfully")
    print(f"Total VCF records: {total_records:,}")
    print(f"Total genotypes: {total_genotypes:,}")
    print(f"Total samples: {len(sample_ids)}")
    print(f"Total loading time: {elapsed:.2f} s")
    print("=" * 50)

if __name__ == "__main__":
    main()