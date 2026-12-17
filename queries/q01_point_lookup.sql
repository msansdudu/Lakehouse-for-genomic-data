-- Q01: Поиск по точной геномной координате.
-- Тип операции: точечная фильтрация.

SELECT *
FROM vcf_records
WHERE chromosome = 'chr1'
  AND position = 126113;