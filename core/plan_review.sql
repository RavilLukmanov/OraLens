-- OL009. Check the access path before changing the predicate.
SELECT title FROM books WHERE TRIM(title) = :title;
SELECT title FROM books WHERE title = TRIM(:title);

-- OL035. Compare repeated expressions with separate inputs.
SELECT UPPER(title) AS first_title, UPPER(title) AS second_title FROM books;
SELECT (SELECT COUNT(*) FROM books) AS n,
       (SELECT COUNT(*) FROM books) AS n_again FROM dual;
SELECT UPPER(title), LOWER(title) FROM books;

-- OL017. Only the inner cursor is opened inside an enclosing loop.
BEGIN
  FOR a IN (SELECT author_id FROM authors) LOOP
    FOR b IN (SELECT title FROM books WHERE author_id = a.author_id) LOOP
      NULL;
    END LOOP;
  END LOOP;
END;
/
