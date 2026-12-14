-- Unknown even for books that have no author.
SELECT title FROM demo.books
WHERE author_id = NULL;

-- This returns books without an author.
SELECT title FROM demo.books
WHERE author_id IS NULL;
