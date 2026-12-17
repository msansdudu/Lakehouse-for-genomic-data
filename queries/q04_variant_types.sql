-- Q04: Классификация генетических вариантов.
-- Тип операции: вычисляемая агрегация.
-- Используется упрощённая классификация
-- на основе содержимого и длины аллелей.

SELECT
    CASE
        WHEN alt LIKE '%,%'
            THEN 'Multiallelic'

        WHEN ref !~ '^[ACGT]+$'
          OR alt !~ '^[ACGT]+$'
            THEN 'Other'

        WHEN LENGTH(ref) = 1
         AND LENGTH(alt) = 1
         AND ref <> alt
            THEN 'SNP'

        WHEN LENGTH(ref) < LENGTH(alt)
            THEN 'Insertion'

        WHEN LENGTH(ref) > LENGTH(alt)
            THEN 'Deletion'

        ELSE 'Other'
    END AS variant_type,

    COUNT(*) AS record_count

FROM vcf_records
GROUP BY variant_type
ORDER BY record_count DESC;