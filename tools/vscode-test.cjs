const v=require('vscode'),assert=require('assert'),fs=require('fs');
exports.run=async function(){
 const doc=await v.workspace.openTextDocument({language:'sql',content:'SELECT 1 FROM dual WHERE 1 = NULL;'});
 await v.window.showTextDocument(doc);
 await v.commands.executeCommand('oralens.review');
 for(let i=0;i<60&&!v.languages.getDiagnostics(doc.uri).some(x=>x.code==='OL005');i++)await new Promise(r=>setTimeout(r,150));
 assert(v.languages.getDiagnostics(doc.uri).some(x=>x.code==='OL005'));
 const e=new v.WorkspaceEdit();
 e.replace(doc.uri,doc.lineAt(0).range,'SELECT 1 FROM dual WHERE 1 IS NULL;');
 await v.workspace.applyEdit(e);
 await v.commands.executeCommand('oralens.review');
 await new Promise(r=>setTimeout(r,1500));
 assert(!v.languages.getDiagnostics(doc.uri).some(x=>x.code==='OL005'));
 console.log('OraLens integration passed',v.version);
};
