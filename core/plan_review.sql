-- OL009. Check the access path before changing the predicate.
SELECT title FROM books WHERE TRIM(title) = :title;
SELECT title FROM books WHERE title = TRIM(:title);
