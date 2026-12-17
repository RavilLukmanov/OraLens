-- Review the denominator before deciding how to represent an empty result.
SELECT 100 / COUNT(*) FROM demo.books WHERE book_id > :last_id;
SELECT 100 / NULLIF(COUNT(*), 0) FROM demo.books WHERE book_id > :last_id;
