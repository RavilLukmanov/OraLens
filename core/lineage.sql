WITH titles AS (
    SELECT b.title AS book_name
    FROM demo.books b
)
SELECT v.caption
FROM (
    SELECT t.book_name AS caption
    FROM titles t
) v;
