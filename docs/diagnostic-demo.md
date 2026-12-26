# Four Oracle errors in under two minutes

Run `node tools/demo_diagnostics.cjs` from the repository root. Each example uses the diagnostic engine locally. A caret marks the source token, followed by a control in which that particular hint disappears. No Oracle instance is needed.

For an interactive walkthrough, open [Online review](https://ravillukmanov.github.io/OraLens/review.html), paste the first statement, open **Explain Oracle errors** and enter the error code. Select the matching source hint. Repeat with the control.

## ORA-01722 · Invalid number

```sql
select to_number('A12') from dual
```

The input contains a letter. If it is a code, preserve it as text. For the numeric control, use `to_number('12')`.

## ORA-06502 · Buffer length

```sql
declare v varchar2(2); begin v:='ABC'; end;
```

Three characters cannot fit in two. Try `varchar2(3)` if the intended contract allows three characters. Check byte semantics separately for multibyte data.

## ORA-01790 · UNION column types

```sql
select 1 from dual union all select 'X' from dual
```

Branch two, column one returns text. If both values represent codes, change the first expression to `'1'`. Replacing UNION ALL with UNION does not align their types.

## ORA-01008 · Missing bind

```sql
declare n number; begin execute immediate 'select :x from dual' into n; end;
```

INTO receives the output. The input placeholder still needs a value. Add `using 1` after `into n`.

These examples illustrate possible causes. Oracle did not execute the statements. A missing hint cannot certify correctness.
