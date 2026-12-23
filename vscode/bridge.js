'use strict';
const {execFile} = require('node:child_process');
const path = require('node:path');
const os = require('node:os');
const script = [
  'import json,sys',
  'from oralens.oralens import analyze',
  'sql=sys.stdin.buffer.read().decode("utf-8")',
  'print(json.dumps([x._asdict() for x in analyze(sql)[:500]]))'
].join('\n');

function review(sql, python, done) {
  if (python && !path.isAbsolute(python)) throw Error('Use an absolute Python path.');
  if (Buffer.byteLength(sql)>1000000) throw Error('Review limit is 1 MB.');
  const child=execFile(python || (process.platform==='win32'?'python':'python3'),
    ['-I','-c',script],{cwd:os.homedir(),timeout:15000,maxBuffer:2097152,windowsHide:true},
    (error,out)=>{
      if(error) return done(new Error('Check oralens installation and oralens.python. Timeout is 15 seconds.'));
      let rows;
      try { rows=JSON.parse(out); if(!Array.isArray(rows)) throw Error(); }
      catch { return done(new Error('Invalid OraLens response.')); }
      done(null,rows);
    });
  child.stdin.on('error',()=>{}); // Early interpreter exit is reported by execFile.
  child.stdin.end(sql);
  return child;
}
function offset(line,column){return Array.from(line).slice(0,column-1).join('').length;}
module.exports={review,offset};
