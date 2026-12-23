const fs=require('node:fs'),vm=require('node:vm');
const script=fs.readFileSync('docs/review.html','utf8').split('<script>')[1].split('</script>')[0];
const {review,rules}=vm.runInNewContext(script.split('const el=id')[0]+';({review,rules})');
const inputs=JSON.parse(fs.readFileSync(0,'utf8'));
console.log(JSON.stringify({rules:Object.keys(rules),results:inputs.map(s=>review(s).map(f=>f.code))}));
