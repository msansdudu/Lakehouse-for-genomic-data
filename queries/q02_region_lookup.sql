-- Q02: Подсчёт записей в геномном регионе.
-- Тип операции: диапазонная фильтрация.

SELECT COUNT(*) AS record_count
FROM vcf_records
WHERE chromosome = 'chr1'
  AND position BETWEEN 100000 AND 1000000;