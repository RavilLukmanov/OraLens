-- OL022: neither alternative can match book 1.
SELECT book_id FROM demo.books
WHERE book_id = 1
  AND (book_id = 2 OR book_id = 3);

-- No conflict: the second alternative allows book 1.
SELECT book_id FROM demo.books
WHERE book_id = 1
  AND (book_id = 2 OR book_id = 1);
