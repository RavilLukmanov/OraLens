// Run with node tools/test_routine_reach.js. No browser or database needed.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const source = fs.readFileSync(path.join(__dirname, '..', 'desktop.html'), 'utf8')
const start = source.indexOf('function routineIndex(')
const end = source.indexOf('function showRoutineReview(', start)
assert(start >= 0 && end > start)
const {routineIndex, routineReach} = require('node:vm').runInNewContext(
  source.slice(start, end) + '\n;({routineIndex, routineReach})'
)
const data = {routines: [{}, {}, {}, {}], rows: [
  {operation: 'CALL', caller: 0, target: 1},
  {operation: 'CALL', caller: 1, target: 2},
  {operation: 'CALL', caller: 2, target: 1},
  {operation: 'CALL', caller: null, target: 0},
  {operation: 'CALL', caller: 2, target: null},
  {operation: 'SELECT', kind: 'Table / view', owner: 1, name: 'BOOKS'},
  {operation: 'SELECT', kind: 'Table / view', owner: 2, name: 'BOOKS'},
  {operation: 'SELECT', kind: 'CTE', owner: 1, name: 'TEMP_BOOKS'},
  {operation: 'UPDATE', kind: 'Table / view', owner: 2, name: 'BOOKS'},
  {operation: 'DELETE', kind: 'Table / view', owner: 3, name: 'OTHER'}
]}
const index = routineIndex(data)
const result = routineReach(2, index, data)
assert.deepEqual(Array.from(result.impact, x => x.depth), [1, 2])
assert.equal(result.scripts[0].depth, 3)
assert.deepEqual([result.reads, result.writes, result.unknown, result.access.length], [1, 1, 1, 3])
assert.equal(routineReach(3, index, data).impact.length, 0)
data.rows.push({operation: 'CALL', caller: 0, target: 2})
const direct = routineReach(2, routineIndex(data), data)
assert.deepEqual(Array.from(direct.impact, x => x.depth), [1, 1])
