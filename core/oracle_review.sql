-- Load the sample schema. OL010 flags the first two comparisons.
SELECT * FROM demo.books for_sale WHERE 12 = for_sale.title;
SELECT * FROM demo.books b JOIN demo.authors a ON b.title = a.author_id;
SELECT * FROM demo.books b JOIN demo.authors a ON b.author_id = a.author_id;
