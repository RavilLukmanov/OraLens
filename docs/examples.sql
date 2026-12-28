-- OraLens 1.1.0 | synthetic review lab. Analyze, do not execute.
-- 1. OL005. Missing author vs a comparison that never returns TRUE.
SELECT title FROM books WHERE author_id = NULL;
SELECT title FROM books WHERE author_id IS NULL;

-- OL005, continued. <> NULL does not find books with known authors.
SELECT title FROM books WHERE author_id <> NULL;
SELECT title FROM books WHERE author_id IS NOT NULL;

-- 2. OL018. A NULL result is appropriate only if the report allows it.
SELECT price / 0 FROM books;
SELECT price / NULLIF(quantity, 0) FROM books;

-- 3. OL024. Confirm that removing NULL reflects the intended exclusion.
SELECT id FROM books WHERE id NOT IN (2, NULL);
SELECT id FROM books WHERE id NOT IN (2);
