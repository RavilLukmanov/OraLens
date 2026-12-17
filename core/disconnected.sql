-- OL025: filtering books alone still pairs each match with every author.
SELECT b.title, a.name
FROM demo.books b, demo.authors a
WHERE b.book_id = 1;

-- The relationship now connects both sources.
SELECT b.title, a.name
FROM demo.books b, demo.authors a
WHERE b.book_id = 1 AND b.author_id = a.author_id;
