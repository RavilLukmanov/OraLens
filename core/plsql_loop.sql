CREATE OR REPLACE PROCEDURE demo_review (
    p_limit IN PLS_INTEGER,
    p_note  IN VARCHAR2
) IS
    l_count NUMBER;
BEGIN
    FOR i IN 1..p_limit LOOP
        SELECT COUNT(*) INTO l_count FROM demo.books WHERE author_id = i;
        DBMS_OUTPUT.PUT_LINE(l_count / 0);
    END LOOP;
END demo_review;
/
