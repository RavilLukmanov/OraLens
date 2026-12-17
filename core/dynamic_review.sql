-- Static review example. No database or schema is required.
DECLARE
  stmt VARCHAR2(4000);
  cur SYS_REFCURSOR;
BEGIN
  stmt := q'[SELECT title FROM books]';
  stmt := stmt || ' WHERE author_id = NULL';
  OPEN cur FOR stmt;
  CLOSE cur;
  OPEN cur FOR 'SELECT title FROM books WHERE author_id = :id' USING 42;
  CLOSE cur;
  OPEN cur FOR get_report_sql();
  CLOSE cur;
END;
/
