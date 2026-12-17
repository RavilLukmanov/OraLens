DECLARE CURSOR books_cur IS SELECT book_id FROM demo.books; BEGIN
  OPEN books_cur;
END;
/
DECLARE CURSOR books_cur IS SELECT book_id FROM demo.books; BEGIN
  OPEN books_cur;
  CLOSE books_cur;
END;
/
