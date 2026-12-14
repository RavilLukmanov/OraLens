SELECT a.author_id
FROM demo.authors a
WHERE a.author_id NOT IN (
    SELECT b.author_id FROM demo.books b
);

-- No warning expected. AUTHORS.AUTHOR_ID is declared NOT NULL.
SELECT b.author_id
FROM demo.books b
WHERE b.author_id NOT IN (
    SELECT a.author_id FROM demo.authors a
);
