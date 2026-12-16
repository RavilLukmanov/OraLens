-- OL022: neither endpoint can satisfy both comparisons.
SELECT book_id FROM demo.books
WHERE book_id > 100 AND book_id <= 100;

-- OL023: the stricter bound already implies the weaker one.
SELECT book_id FROM demo.books
WHERE book_id > 100 AND book_id > 50;

-- OL024: a non-matching ID still compares to NULL.
SELECT book_id FROM demo.books
WHERE book_id NOT IN (1, 2, NULL);
