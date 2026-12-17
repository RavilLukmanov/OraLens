-- Static review only. Do not execute this example.
UPDATE demo.books SET title = :title;
DELETE FROM demo.books;

-- Scoped controls.
UPDATE demo.books SET title = :title WHERE book_id = :id;
DELETE FROM demo.books WHERE book_id = :id;
