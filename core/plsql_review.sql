DECLARE
    l_unused NUMBER;
    l_total PLS_INTEGER := 0;
BEGIN
    FOR i IN 1..3 LOOP
        l_total := l_total + i;
        COMMIT;
    END LOOP;
EXCEPTION
    WHEN OTHERS THEN
        NULL;
END;
/
