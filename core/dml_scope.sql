-- Static review only. Do not execute this example.
UPDATE demo.books SET title = :title;
DELETE FROM demo.books;

-- Scoped controls.
UPDATE demo.books SET title = :title WHERE book_id = :id;
DELETE FROM demo.books WHERE book_id = :id;

-- Constant filters and an always-true OR branch.
UPDATE demo.books SET title = :title WHERE 1 = 1;
DELETE FROM demo.books WHERE book_id = :id OR (2 > 1 AND 3 <> 4);

-- These controls still restrict rows.
UPDATE demo.books SET title = :title WHERE 1 = 1 AND book_id = :id;
DELETE FROM demo.books WHERE 1 = 0;
