SELECT b.titel,
       author_id,
       x.name
FROM demo.books b
JOIN demo.authors a ON a.author_id = b.author_id;
