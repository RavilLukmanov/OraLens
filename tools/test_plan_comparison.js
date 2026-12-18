// Test the offline comparison without reading a database or user files.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const source = fs.readFileSync(path.join(__dirname, '..', 'desktop.html'), 'utf8')
const start = source.indexOf('const planMetrics=')
const end = source.indexOf('function renderComparison(', start)
assert(start >= 0 && end > start)
const {comparisonHtml, planVerdict, planPercent} = require('node:vm').runInNewContext(
  source.slice(start, end) + '\n;({comparisonHtml, planVerdict, planPercent})'
)
const metrics = {}
for (const key of ['elapsed','buffers','reads','writes','actual','starts']) {
  metrics[key] = {a:1, b:1.1, delta:.1, percent:10}
}
const comparison = {metrics, reason:''}
assert.match(planVerdict(comparison, 10), /Possible regression/)
assert.match(planVerdict(comparison, 20), /within/)
assert.match(planVerdict({...comparison, reason:'Missing'}, 5), /Inconclusive/)
assert.equal(planPercent(null), '—')
assert.equal(planPercent(0), '0%')
const plan = {hash:'987654321', rows:[{
  id:1, op:'PRIVATE_OPERATION', category:'Full scan', name:'PRIVATE_OBJECT',
  change:'Added', cost:'PRIVATE_COST'
}]}
const html = comparisonHtml({comparison, a:plan, b:plan, sql:'PRIVATE_SQL'}, 20)
assert.doesNotMatch(html, /PRIVATE_|987654321|<script|https?:/i)
assert.match(html, /Full scan/)
assert.match(html, /20%/)
assert.match(html, /default-src 'none'/)
