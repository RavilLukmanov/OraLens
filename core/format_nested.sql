WITH titles AS (SELECT author_id, title FROM demo.books WHERE title IS NOT NULL)
SELECT a.author_id, CASE WHEN a.name IS NULL THEN 'Unknown' ELSE a.name END AS label FROM demo.authors a WHERE EXISTS (SELECT 1 FROM titles t WHERE t.author_id = a.author_id);
