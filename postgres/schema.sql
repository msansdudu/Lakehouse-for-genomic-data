BEGIN;

CREATE TABLE vcf_files (
    file_id          INTEGER PRIMARY KEY,
    file_name        TEXT NOT NULL,
    dataset          TEXT NOT NULL,
    reference_build  TEXT NOT NULL,

    UNIQUE (dataset, reference_build, file_name)
);

CREATE TABLE samples (
    sample_id    INTEGER PRIMARY KEY,
    sample_name  TEXT NOT NULL UNIQUE
);

CREATE TABLE vcf_records (
    record_id    BIGINT PRIMARY KEY,
    file_id      INTEGER NOT NULL
                 REFERENCES vcf_files(file_id),
    record_no    BIGINT NOT NULL CHECK (record_no > 0),
    chromosome   TEXT NOT NULL,
    position     BIGINT NOT NULL CHECK (position >= 0),
    vcf_id       TEXT,
    ref          TEXT NOT NULL,
    alt          TEXT NOT NULL,
    qual         DOUBLE PRECISION,
    filter       TEXT NOT NULL,
    info         TEXT NOT NULL,
    format       TEXT,

    UNIQUE (file_id, record_no)
);

CREATE TABLE genotypes (
    record_id    BIGINT NOT NULL
                 REFERENCES vcf_records(record_id),
    sample_id    INTEGER NOT NULL
                 REFERENCES samples(sample_id),
    gt           TEXT,
    sample_data  TEXT NOT NULL,

    PRIMARY KEY (record_id, sample_id)
);

COMMIT;