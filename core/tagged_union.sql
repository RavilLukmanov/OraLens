SELECT DISTINCT 1 AS source_id, book_id FROM demo.books
UNION
SELECT DISTINCT 2 AS source_id, author_id FROM demo.authors;

SELECT DISTINCT 1 AS source_id, book_id FROM demo.books
UNION ALL
SELECT DISTINCT 2 AS source_id, author_id FROM demo.authors;
