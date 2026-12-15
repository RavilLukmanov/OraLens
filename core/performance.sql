SELECT b.book_id FROM demo.books b WHERE UPPER(b.title) = :title;
SELECT b.book_id FROM demo.books b WHERE b.title = 123;
SELECT title FROM demo.books WHERE title LIKE '%guide';
SELECT a.name, b.title FROM demo.authors a, demo.books b;
SELECT DISTINCT COUNT(*) FROM demo.books;
