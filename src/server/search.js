'use strict';
// Run expressions outside the UI thread. The caller terminates over-budget jobs.
self.onmessage=({data:{needle,regex,sensitive,rows}})=>{
    try{
        const expr=regex?new RegExp(needle,sensitive?'u':'iu'):null;
        const norm=s=>sensitive?s:s.toLocaleLowerCase('ru');
        const q=norm(needle);
        const result=[];
        rows.forEach(([key,text])=>{
            if(expr?expr.test(text):norm(text).includes(q))result.push(key);
        });
        postMessage({result});
    } catch {postMessage({error:'Проверьте синтаксис регулярного выражения.'});}
};
