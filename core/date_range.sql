-- A return at 14:30 on December 31 is missing here.
SELECT loan_id FROM demo.loans
WHERE returned_at BETWEEN DATE '2026-12-01' AND DATE '2026-12-31';

-- Include all of December, up to but excluding January 1.
SELECT loan_id FROM demo.loans
WHERE returned_at >= DATE '2026-12-01'
  AND returned_at < DATE '2027-01-01';
