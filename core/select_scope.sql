DECLARE book_title VARCHAR2(200); BEGIN
  SELECT title INTO book_title FROM demo.books WHERE author_id = 1;
END;
/
DECLARE book_title VARCHAR2(200); BEGIN
  SELECT title INTO book_title FROM demo.books WHERE author_id = 1;
EXCEPTION
  WHEN NO_DATA_FOUND OR TOO_MANY_ROWS THEN RAISE;
END;
/
