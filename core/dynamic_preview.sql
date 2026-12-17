-- Static example for Desktop. Use a numeric value or NULL for CATEGORY_ID.
DECLARE
  category_id NUMBER;
  stmt VARCHAR2(4000);
  cur SYS_REFCURSOR;
  min_id NUMBER := 1;
BEGIN
  stmt := 'SELECT title FROM books WHERE category = ' || category_id;
  stmt := stmt || ' AND book_id >= :minimum AND author_id <> ' || category_id;
  OPEN cur FOR stmt USING min_id;
  CLOSE cur;
END;
/
