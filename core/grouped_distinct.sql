-- Each output row retains its complete grouping key.
SELECT DISTINCT author_id, COUNT(*) FROM demo.books GROUP BY author_id;

-- Different authors can have the same count.
SELECT DISTINCT COUNT(*) FROM demo.books GROUP BY author_id;
