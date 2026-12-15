CREATE OR REPLACE PACKAGE BODY demo.reporting AS
    PROCEDURE refresh_titles IS
    BEGIN
        DELETE FROM demo.title_report;

        INSERT INTO demo.title_report (author_id, title)
        WITH books AS (
            SELECT b.author_id, b.title FROM demo.books b
        ), attributed AS (
            SELECT a.author_id, b.title
            FROM books b
            JOIN demo.authors a ON a.author_id = b.author_id
        )
        SELECT author_id, demo.labels.clean_title(title)
        FROM attributed;

        demo.audit_log.record_refresh();
    END refresh_titles;
END reporting;
/
