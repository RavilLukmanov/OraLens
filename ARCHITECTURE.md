# OraLens review architecture

## Data flow

Desktop serves a local page on loopback. A review request carries SQL and optionally a schema export. Desktop decodes the export into a temporary file for the metadata loader. Treat SQL, exports and downloaded reports as private. Use synthetic fixtures in issues and tests.

The CLI and Desktop share the same review engine. A Source holds the original SQL, masked text, date information and a line index. Desktop reuses the masked text for overview counts. Rules map offsets back to the original text. The engine does not execute SQL or validate it against Oracle.

The shared [lexer](core/oracle_lexer.py) identifies comments, quoted identifiers and string literals before structural analysis. Review uses length-preserving masks and scans only the token classes needed by each pass. The formatter uses the same protected spans, keeps comments, rejects unsupported quoting and compares token signatures before returning a preview. This check cannot prove semantic equivalence. Compare SQL works on lines and includes whitespace.

## Evidence and limits

- OL002 streams masked tokens up to each simple NOT IN candidate. A stack tracks WITH names by parenthesis depth. Unknown headers suppress unqualified lookup within their scope. Schema-qualified references remain eligible.
- OL005 recognizes a parenthesized NULL on either side and skips direct concatenations. OL004 defers to OL005 for the same direct NULL comparison. More complex expressions need scope-aware parsing.
- The local page uses a fresh script nonce per response. Tests check the response headers and markup. The Chromium suite exercises editor actions, file handling and review navigation using synthetic examples. Oracle execution is outside the static analyzer.
- Desktop processes requests serially. Large imports can delay other actions. The 12 MB request limit, 64 MiB declared ZIP expansion limit and worksheet dimensions bound different inputs. They do not cap Python memory. Measure import memory separately before raising limits.

## Reproducing the review benchmark

Run `python3 -m benchmarks.review` from the repository root. The test measures desktop.review without a catalog, HTTP, JSON serialization or browser rendering. Each repeated query produces two findings. Values below are medians of three runs on one machine with Python 3.13. They are observations, not CI thresholds.

| Statements | Findings | Before | Shared source and line index |
| ---: | ---: | ---: | ---: |
| 1,000 | 2,000 | 114 ms | 44 ms |
| 4,000 | 8,000 | 845 ms | 164 ms |

For a baseline comparison, run the same benchmark module with the previous engine and Desktop code. The repeated input does not represent nested queries or large schemas.

## Plan diagnostics

[Plan parsing](core/plans.py) retains optional I/O and memory fields and
computes totals, per-start statistics and independent top-five rankings.
Only explicit A-Time is converted to seconds for ordering. Plan matching
is opt-in. The Desktop handler resolves Advisor coordinates against table
references in one editor statement and returns source locations and up to
20 step IDs per match. No connection to Oracle is required.

The two-plan comparison uses only step 0 for root deltas. Unique active
operation/object pairs receive counterpart IDs and numeric before/after
counters. Repeated pairs are left ambiguous. The client applies the
selected regression threshold and creates a script-free HTML export
from fixed labels, numeric metrics, step IDs and coarse operation classes.

## Performance Advisor

The performance request runs standard analysis and merges selected
findings with Desktop-only checks in [advisor.py](core/advisor.py).
Source offsets identify duplicates. The scanner compares static tokens
in memory, retains original literal spelling and reuses the standalone
DML guard for embedded statements. Responses contain fixed messages,
priorities and coordinates. Neither SQL nor expression keys are returned.
The panel invalidates pending requests on editor changes.

[Rewrite review](core/rewrite_review.py) traverses the masked SELECT tree
and uses statement-relative offsets. Scope parents bound outer alias lookup
to 32 levels. Top-level CTE dependencies are traversed from the main query.
Unreachable blocks do not contribute repeated reads. Unresolved sources
suppress unused CTE hints. Advice and expected effects are fixed text.

## Dependency Explorer

The dependencies request is separate from review and uses only the active SQL text. It reuses the length-preserving mask and line index. The scanner records the current routine and parenthesis context, resets CTE visibility at each statement and assigns a declaration position to each CTE. Responses are capped at 2,000 references. Desktop discards stale responses when the editor changes. Map filters and pagination run locally in the page.

Routine definitions receive document-local IDs. Calls resolve against
enclosing routines, slash-delimited units, package names and standalone
definitions. Ambiguous matches never form edges. An iterative Kosaraju
pass finds strongly connected components and self calls. The graph omits
dynamic SQL. It describes possible calls without proving reachability or
termination. Incomplete scans disable linking and cycle detection.

References carry the owning routine ID even inside CTEs. The browser
indexes incoming and outgoing edges once, then runs two breadth-first
searches per selected root. Visited sets suppress cycles and duplicate
paths. Only direct references contribute to summary counts. Decision
tokens are counted in the current routine frame. A second masked token
pass suppresses unused hints for ambiguous names and bare references.
No per-root transitive closure is persisted.

## SELECT trees and scope

[query_tree.py](core/query_tree.py) builds a partial abstract syntax tree for each balanced, masked statement during catalog-backed column review. The tree stores groups and set branches by index. Each SELECT records its projection width, direct column references, labels and FROM position. Source offsets are relative to the statement. Expressions stay opaque. Unbalanced statements produce no tree.

Structural containment and name lookup use separate links. A scalar subquery can refer to an outer alias. Ordinary inline views and CTE bodies start independent scopes. The iterative postorder pass resolves child outputs before consumers. Lineage through set operations, complex expressions and nested WITH clauses remains outside this pass.

[aliases.py](core/aliases.py) uses the tree for OL006–OL008 and Desktop lineage. It publishes derived outputs only when each projected item resolves to one physical column with a unique output label. OL002 still uses physical catalog nullability. Other checks retain their own predicate and procedural logic.

Run `python3 core/test_corpus.py` and `python3 -m unittest discover -s core` after parser changes. The corpus compares rule codes. The tree tests also check positions, scope isolation and malformed input.

## Boolean expressions

[logic_tree.py](core/logic_tree.py) consumes the shared masked token stream and yields a separate tree per supported condition. Predicate nodes keep source offsets. Comparison, BETWEEN, IN and EXISTS bind before NOT, then AND, then OR. Parentheses are explicit nodes. CASE arms and inner queries yield independent conditions. The parser and rule traversal use explicit stacks so deeply nested filters do not require recursive Python calls.

OL001 walks each group in source order. OL005 checks direct NULL operands of equality and inequality predicates. Scalar calculations, function semantics and list contents are opaque. The tree preserves predicate boundaries and does not execute or rewrite SQL. OL004 shares the WHERE tree. [Outer join review](core/outer_join.py) combines rejected aliases by union for AND and intersection for OR. NOT reverses the combination and flips NULL tests. Direct comparisons with unmatched columns evaluate to UNKNOWN even under negation. An iterative traversal keeps the earliest evidence per alias without expanding the predicate into all combinations.

Run `python3 -m unittest discover -s core -p test_logic_tree.py` for precedence, clause isolation, positions and depth tests.

[Constraint checks](core/constraints.py) traverse the boolean tree iteratively. AND shares limits by qualified name. OR starts independent branches for local checks. A second OL022 pass replays predicates into fresh limits for each alternative of a grouped conjunction. It reports at the outer AND only when every path conflicts. The pass stops at 64 alternatives per group or 2,048 node visits and predicate replays per condition. Incomplete proofs produce no group warning. Numeric IN sets hold up to 64 distinct values. Decimal and Gregorian date endpoints record strictness in separate domains. NULL requirements and excluded values are tracked separately. OL022–OL024 use fixed messages so CI annotations omit SQL text. See the [limits and examples](core/README.md).

## Source connectivity

[OL025](core/performance.py) builds an undirected graph for a flat comma-separated FROM list with simple WHERE filters. Each alias is a vertex. Direct comparisons between qualified columns add edges, including a single Oracle (+) marker on either side. The graph checks connectivity only. An iterative traversal from the first source identifies the first unreachable source in SQL order. Unsupported terms abandon the check for that statement. The graph uses linear space in the number of sources and links. The [example](core/disconnected.sql) is checked in Core and Desktop.

## DML scope

[OL026](core/dml.py) uses the masked token stream and parenthesis depth to locate the outer WHERE. Statement boundaries include semicolons, script separators and simple procedural BEGIN, THEN, ELSE and LOOP boundaries. MERGE actions are not treated as standalone UPDATE or DELETE. Procedural CASE statements retain their branch scope across semicolons. Double-quoted targets are recognized using only the original token type, without including their names in findings. Fixed messages omit target names and values.

For constant filters the rule uses an iterative pass over the boolean tree. Leaves can prove truth through bounded integer comparisons. All other leaves remain unproved. Negation never turns an unproved expression into proof. Unsupported clause boundaries abort the proof to avoid trusting a partial filter.

## Aggregate review

OL027 scans masked projection text in flat SELECT statements. It flags direct SUM, AVG and COUNT divisors for review and leaves literal zero to OL018. No table data is accessed.

OL028 resolves the subquery and aggregate argument groups through the partial SELECT tree. It limits detection to one direct aggregate on a simple source. A statement containing set operators is skipped. OL028 does not infer a column's nullability from the catalog.

## SELECT review

OL029 matches two complete, flat DISTINCT branches with different leading decimal integer tags and one direct column each. It compares numeric values so 01 and 1 are treated as the same tag.

OL030 checks the direct SELECT-list groups of the root SELECT tree. It requires different inner and outer aliases joined by one qualified equality. It makes no execution-count estimate.

OL031 compares the qualified names of simple grouping keys with direct column projections from the SELECT tree. Output aliases are ignored when matching input keys. Missing or unsupported keys stop the check.

## PL/SQL scope checks

In a final WHEN OTHERS handler, OL015 recognizes NULL, bare RETURN or a lone ROLLBACK. OL032 checks a fixed-result statement. Both allow one leading plain ROLLBACK and skip handlers with additional statements. The block scanner delays findings until the enclosing unit closes.

OL033 tracks explicit local declarations and unmatched OPEN locations per lexical block. Anonymous child blocks resolve names outward until a declaration boundary. Same-name inner cursors remain independent. CLOSE consumes the matching pending OPEN without path analysis.

OL034 defers simple SELECT INTO findings until block closure. It subtracts the exceptions covered by each handler and forwards remaining requirements through enclosing executable blocks. A separately declared routine is a boundary. This does not model runtime control flow or prove that a handler recovers correctly.

## Desktop presentation and reports

Desktop adds severity to review results. The dashboard uses the complete active report and applies severity and rule filters before slicing pages of 100. CLI findings and GitHub Action enforcement are unchanged. The HTML export serializes only static rule labels, rule IDs, severity flags and positions into a standalone document. A nonce allows its inline viewer script. It does not load external resources or use the Desktop session.

OL035 compares structured keys within one outer SELECT list. Keys retain the
function, argument tokens and any supported scalar aggregate query tokens.
Output aliases are excluded. The scan records subsequent matches and does
not infer optimizer behavior. OL017 distinguishes an inline cursor query
opened within a surrounding loop from a cursor header outside that loop.

## Dynamic SQL

The extractor recognizes EXECUTE IMMEDIATE and OPEN cursor FOR operands in
masked PL/SQL. It decodes ordinary, national and alternative Oracle literals
with a character offset map. Bind and INTO clauses stay outside the SQL text.

Only consecutive simple assignments within one straight-line sequence share
values. Control-flow boundaries, unrelated statements, unknown operands and
execution sites clear the environment. Parentheses and concatenation are
supported. A 100,000-character literal limit and 500,000-character cumulative
operand budget bound copying. The extractor never evaluates functions.

Simple unknown identifiers inside concatenations become typed spans with
decoded offsets and source positions. Literal text that resembles a marker
is never interpreted as an operand. Partial statements (up to 512 spans)
are excluded from automatic findings. Calls inside concatenations become opaque slots
keyed by source location. Standalone calls stay unresolved.

The loopback preview endpoint reconstructs a requested site on demand.
Simulation derives the same spans from source, permits exactly the expected
parameter names and caps each input at 1,024 characters and output at 250,000.
The review runs once without recursive dynamic analysis. Only the preview
dialog receives simulated text and findings. Constant previews and completed simulations compare positional binds
for OPEN FOR queries and EXECUTE IMMEDIATE queries or DML. Masked tokens
exclude strings and comments. Only top-level commas separate USING arguments.
Repeated names consume separate positions. Each preview maps up to 100
slots per group to original source coordinates without exposing argument
expressions. DML output placeholders after RETURNING INTO have a separate
target list. Quoted binds, anonymous blocks and malformed lists are skipped.

An iterative stack forks assignment environments for IF, ELSIF and CASE.
Each arm starts from its parent environment. END IF joins up to 16 paths
at a maximum tracked depth of eight. Missing ELSE, unsupported statements
or exceeded limits discard uncertain state. The original extraction budget
is shared across all alternatives. Each path counts toward the preview limit.

A single CASE expression with ELSE expands at its original token offsets.
Nested CASE expressions and excess alternatives are left unresolved.

Procedure resolution accepts one flat declaration scope with distinct local
procedures and simple scalar formals. Only simple identifier arguments,
positional or named, are mapped. A verified body contains only NULL or
simple assignments to writable formals from literals or other formals.
Writes to an enclosing variable, calls in the body, overloads, external
routines and ambiguous signatures clear all tracked values. Reports include
only the source line and mode summary for the preceding call.

## Editor identifiers

[Identifier lookup](core/editor.py) uses the source mask to exclude
protected spans. The client converts code point offsets to UTF-16 ranges
before highlighting or previewing replacements. Rename accepts only
a single restricted anonymous block and rechecks the active document
and source snapshot before applying the preview.
