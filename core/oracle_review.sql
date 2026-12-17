-- Load the sample schema. OL010 flags the first two comparisons.
SELECT * FROM demo.books for_sale WHERE 12 = for_sale.title;
SELECT * FROM demo.books b JOIN demo.authors a ON b.title = a.author_id;
SELECT * FROM demo.books b JOIN demo.authors a ON b.author_id = a.author_id;

-- OL025 points to the unconnected third table. The next query connects it.
SELECT * FROM demo.books b, demo.authors a, demo.books c
WHERE b.author_id = a.author_id(+);
SELECT * FROM demo.books b, demo.authors a, demo.books c
WHERE b.author_id = a.author_id(+) AND b.book_id = c.book_id;

-- OL012 reports the unfiltered product once.
SELECT * FROM demo.books b, demo.authors a, demo.books c;

-- OL015 flags a silent exit. The second block propagates the error.
BEGIN
  NULL;
EXCEPTION WHEN OTHERS THEN RETURN;
END;
/
BEGIN
  NULL;
EXCEPTION WHEN OTHERS THEN RAISE;
END;
/
