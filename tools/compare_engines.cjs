const fs=require('node:fs'),vm=require('node:vm');
const script=fs.readFileSync('docs/review.html','utf8').split('<script>')[1].split('</script>')[0];
const {review,rules}=vm.runInNewContext(script.split('const el=id')[0]+';({review,rules})');
const inputs=JSON.parse(fs.readFileSync(0,'utf8'));
// Convert UTF-16 offsets to one-based Unicode code-point coordinates.
function location(s, at) {
 const before=s.slice(0,at), lines=before.split('\n');
 return [lines.length,Array.from(lines.at(-1)).length+1];
}
const findings=inputs.map(s=>review(s));
console.log(JSON.stringify({
 rules:Object.keys(rules),
 results:findings.map(rows=>rows.map(f=>f.code)),
 dmlLocations:findings.map((rows,i)=>rows.filter(f=>f.code==='OL026').map(f=>location(inputs[i],f.at)))
}));
