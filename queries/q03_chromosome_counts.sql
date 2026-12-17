-- Q03: Подсчёт записей по хромосомам.
-- Тип операции: агрегация.

SELECT
    chromosome,
    COUNT(*) AS record_count
FROM vcf_records
GROUP BY chromosome
ORDER BY chromosome;