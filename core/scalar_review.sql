SELECT a.author_id,
       (SELECT COUNT(*) FROM demo.books b WHERE b.author_id = a.author_id) AS book_count
FROM demo.authors a;

-- Independent count for comparison. This answers a different question.
SELECT a.author_id, (SELECT COUNT(*) FROM demo.books b) AS total_books
FROM demo.authors a;
