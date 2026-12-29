// Test the shipped isolated Synapse 2 adapter against publications decoded from both formats.
'use strict';
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {createHash} = require('node:crypto');
const [samples, target] = process.argv.slice(2);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const read = file => JSON.parse(fs.readFileSync(path.join(samples,file)));
const facts = {checks:[]};
async function main() {
    fs.mkdirSync(target);
    const source=path.resolve(__dirname,'../../tools/synapse/extended.mjs');
    const copy=path.join(target,'extended.mjs');
    fs.copyFileSync(source,copy);
    facts.adapter=sha(fs.readFileSync(source));
    assert.equal(facts.adapter,sha(fs.readFileSync(copy)));
    // Only the host digest function is supplied. The adapter is used byte for byte.
    fs.writeFileSync(path.join(target,'sha256.mjs'),
        "import {createHash} from 'node:crypto';\nexport const sha256Hex=x=>createHash('sha256').update(x).digest('hex');\n");
    const {verifyExtended,matcher,effectiveRules}=await import(pathToFileURL(copy).href);
    for(const key of ['Synapse-R1-2.0.0','Synapse-R2-2.0.0']) {
        const source=read(key+'.rows.json'), report=read(key+'.json');
        const check=(ok,msg)=>assert.ok(ok,msg);
        const id=source.Manifest[0].package_id;
        assert.deepEqual(report.en.transfer,report.ru.transfer);
        assert.equal(report.en.transfer.packageId,id);
        const record={key,id};
        verifyExtended(source,check);
        const changed=structuredClone(source);
        changed.ListValues[0].name+='!';
        assert.throws(()=>verifyExtended(changed,check),/package_id/);
        const rules=effectiveRules(source);
        const unsupported=source.ClassTemplates.filter(r=>r.limitation);
        const unavailable=Object.fromEntries(unsupported.map(r=>[r.id,r.limitation]));
        assert.deepEqual(unavailable,report.en.transfer.unavailableMasks);
        record.blocked=unsupported.map(row=>{
            const cls=source.Classes.find(c=>c.id===row.class_id).code;
            const tag=rules.get(row.class_id);
            assert.equal(tag.expression.partial,true);
            const run=matcher(tag.expression,expr=>new RegExp(expr));
            const invalid=run.test('UNUSABLE');
            assert.equal(invalid,null);
            assert.equal(report.en.transfer.automaticCoverage,false);
            const name=row.template_id.replace(/^template\//,'');
            for(const lang of ['en','ru']) {
                assert(report[lang].ruleReport.some(line=>line.includes(cls+' · '+name)));
            }
            return {cls,name,id:row.id,reason:row.limitation,unmatchedValue:invalid};
        });
        if(key.includes('R1')) {
            assert.equal(record.blocked.length,1);
            const pump=source.Classes.find(c=>c.code==='PUMP');
            const checkPump=matcher(rules.get(pump.id).expression,expr=>new RegExp(expr));
            assert.equal(checkPump.test('ALT-123'),true);
            assert.equal(checkPump.test('ALT-12'),false);
            record.pump=[true,false];
        } else assert.equal(record.blocked.length,0);
        console.log(JSON.stringify(record));
        facts.checks.push(record);
    }
    fs.writeFileSync(path.join(target,'results.json'),JSON.stringify(facts,null,2));
}
main().catch(error=>{console.error(error);process.exitCode=1;});
