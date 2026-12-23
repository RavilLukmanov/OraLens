'use strict';
const v=require('vscode');
const {review,offset}=require('./bridge');
function activate(context){
  const diagnostics=v.languages.createDiagnosticCollection('oralens');
  const pending=new Map();
  function clear(doc){
    pending.get(doc)?.kill();
    pending.delete(doc);
    diagnostics.delete(doc.uri);
  }
  function run(doc){
    if(!doc||!v.workspace.isTrusted)return;
    clear(doc);
    const version=doc.version;
    try{
      const child=review(doc.getText(),v.workspace.getConfiguration('oralens').get('python'),(err,rows)=>{
        if(pending.get(doc)!==child)return;
        pending.delete(doc);
        if(doc.isClosed||doc.version!==version)return;
        if(err)return v.window.showErrorMessage(err.message);
        const items=rows.map(r=>{
          const i=r.line-1, line=doc.lineAt(i).text, j=offset(line,r.column);
          const range=doc.getWordRangeAtPosition(new v.Position(i,j)) ||
            new v.Range(i,j,i,Math.min(j+1,line.length));
          const d=new v.Diagnostic(range,r.message,v.DiagnosticSeverity.Warning);
          d.source='OraLens';d.code=r.code;return d;
        });
        diagnostics.set(doc.uri,items);
        v.window.setStatusBarMessage('OraLens · '+items.length+(items.length===500?'+':'')+' warnings',5000);
      });
      pending.set(doc,child);
    }catch(e){v.window.showErrorMessage(e.message);}
  }
  context.subscriptions.push(diagnostics,
    v.commands.registerCommand('oralens.review',()=>run(v.window.activeTextEditor?.document)),
    v.workspace.onDidChangeTextDocument(e=>{if(e.contentChanges.length)clear(e.document);}),
    v.workspace.onDidCloseTextDocument(clear),
    v.workspace.onDidSaveTextDocument(doc=>{
      if(/\.(sql|pls|pks|pkb|plsql)$/i.test(doc.fileName)&&v.workspace.getConfiguration('oralens').get('onSave'))run(doc);
    }),{dispose(){for(const proc of pending.values())proc.kill();pending.clear();}});
}
module.exports={activate};
