-- OL004: the right table must match, even with parentheses.
SELECT a.name, b.title
FROM demo.authors a LEFT JOIN demo.books b ON b.author_id = a.author_id
WHERE (b.book_id = 1);

-- OL004: the OR on the left table cannot rescue the missing book.
SELECT a.name, b.title
FROM demo.authors a LEFT JOIN demo.books b ON b.author_id = a.author_id
WHERE b.book_id > 0 AND (a.author_id = 1 OR a.author_id = 2);

-- No OL004: unmatched authors satisfy the second alternative.
SELECT a.name, b.title
FROM demo.authors a LEFT JOIN demo.books b ON b.author_id = a.author_id
WHERE b.book_id = 1 OR b.book_id IS NULL;
