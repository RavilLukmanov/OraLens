-- An empty input still produces a single NULL maximum.
SELECT author_id FROM demo.authors WHERE author_id NOT IN (SELECT MAX(author_id) FROM demo.books WHERE book_id > :last_id);
SELECT author_id FROM demo.authors WHERE author_id NOT IN (SELECT MAX(author_id) FROM demo.books WHERE book_id > :last_id HAVING COUNT(author_id) > 0);
