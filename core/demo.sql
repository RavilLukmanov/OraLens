-- Which categories should the availability filter apply to?
SELECT title
FROM books
WHERE category = 'History'
   OR category = 'Science'
  AND available = 1;

-- Both categories must be available.
SELECT title
FROM books
WHERE (category = 'History' OR category = 'Science')
  AND available = 1;
