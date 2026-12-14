-- Only authors with at least one available book survive.
SELECT a.author_id, b.title
FROM demo.authors a
LEFT JOIN demo.books b ON b.author_id = a.author_id
WHERE b.available = 1;

-- Keep every author, including those with no available books.
SELECT a.author_id, b.title
FROM demo.authors a
LEFT JOIN demo.books b ON b.author_id = a.author_id
                      AND b.available = 1;
