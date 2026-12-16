create or replace procedure review_demo(p_table varchar2) is
    v_count number;
begin
    select count(*) into v_count from demo.books group by author_id;
    execute immediate 'select count(*) from ' || p_table into v_count;
end review_demo;
/
