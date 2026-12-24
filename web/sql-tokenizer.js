'use strict';
function tokenize(s,paint=false){
 const out=[];
 let i=0;
 while(i<s.length){
  const at=i,c=s[i],pair=s.slice(i,i+2);
  if(/\s/.test(c)){i++;continue}
  if(pair==='--'){i=s.indexOf('\n',i);if(i<0)i=s.length;if(paint)out.push({at,end:i,v:'COMMENT_TEXT'});continue}
  if(pair==='/*'){i=s.indexOf('*/',i+2);if(i<0)throw Error('Unclosed block comment.');i+=2;if(paint)out.push({at,end:i,v:'COMMENT_TEXT'});continue}
  let v=c,first='';
  const q=/^n?q'/i.exec(s.slice(i,i+3));
  if(q){
   const open=s[i+q[0].length],close=({'[':']','{':'}','(':')','<':'>'})[open]||open;
   i+=q[0].length+1;first=s[i];i=s.indexOf(close+"'",i);
   if(i<0)throw Error('Unclosed alternative string.');i+=2;v='STRING_LITERAL';
  }else if(c==="'"||c==='"'||/^n'/i.test(pair)){
   if(/^n'/i.test(pair))i++;
   const quote=s[i++];first=s[i];
   while(true){
    const j=s.indexOf(quote,i);if(j<0)throw Error('Unclosed quoted text.');
    i=j+1;if(s[i]!==quote)break;i++;
   }
   v=quote==='"'?'QUOTED_ID':'STRING_LITERAL';
  }else if(/[\w$#\u0080-\uffff]/.test(c)){
   while(i<s.length&&/[\w$#\u0080-\uffff]/.test(s[i]))i++;
   v=s.slice(at,i).toUpperCase();
  }else if(['!=','<>','<=','>=',':=','=>','||','^='].includes(pair)){v=pair;i+=2}
  else i++;
  out.push({v,at,end:i,first});
 }
 return out;
}
