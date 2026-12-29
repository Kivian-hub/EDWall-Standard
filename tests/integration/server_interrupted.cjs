// Discard the last byte of a successful reply after the real server applied an edit.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {spawn,execFileSync}=require('node:child_process'),{once}=require('node:events');
const {chromium}=require(process.env.EDWALL_PLAYWRIGHT_CORE || 'playwright-core'),base=__dirname,join=path.join;
const out=path.resolve(process.argv[2]),exe=path.resolve(process.argv[3]);
fs.mkdirSync(out);
const folder=join(out,'office'),fixture=join(base,'server_interrupted.py');
function python(...args){return execFileSync('python',['-B',fixture,folder,...args],{encoding:'utf8',windowsHide:true});}
const {tokens,project,hidden}=JSON.parse(python()),hash=data=>crypto.createHash('sha256').update(data).digest('hex');
const server=spawn(exe,[folder,'serve','--stdin'],{windowsHide:true});server.stderr.pipe(process.stderr);
const exit=once(server,'exit'),report={project,exe:hash(fs.readFileSync(exe)),actions:[],receipts:[],views:[],errors:[],network:[],oldProfile:[]};
const save=()=>fs.writeFileSync(join(out,'actions.json'),JSON.stringify(report,null,2));
let browser;
async function run(){
 const [line]=await Promise.race([once(server.stdout,'data'),exit]);
 const url=new URL(line.toString().trim());assert.equal(url.hostname,'127.0.0.1');
 browser=await chromium.launch({channel:'msedge',headless:true,args:['--disable-background-networking','--disable-component-update','--disable-sync','--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE 127.0.0.1','--no-proxy-server']});
 for (const lang of ['en','ru']){
  const ru=lang==='ru',view=ru?'eims':'atlas',tone=ru?'dark':'auto';
  const context=await browser.newContext({serviceWorkers:'block',colorScheme:'light',viewport:{width:1440,height:930},storageState:{cookies:[],origins:[{origin:url.origin,localStorage:[{name:'tectum.ui.theme',value:tone},{name:'edwall.interface.v1',value:view}]}]}});
  await context.addCookies([{url:url.href,name:'soma_ui',value:lang}]);
  const api=async(who,operation,data={},status=200)=>{
    const req={op:operation,project,...data};
    const res=await context.request.post(url.origin+'/api',{headers:{'X-Soma-Language':lang,Authorization:'Bearer '+tokens[who]},data:req});
    const raw=await res.body();const info={who,operation,lang,status:res.status(),digest:hash(raw),size:raw.length};
    report.actions.push(info);save();
    assert.equal(res.status(),status,JSON.stringify([operation,who,res.status(),raw.toString().slice(0,150)]));
    if(status===200 && operation==='export'){assert.equal(raw.subarray(0,2).toString(),'PK');fs.writeFileSync(join(out,lang+'-'+who+'.zip'),raw);return;}
    const parsed=JSON.parse(raw.toString());
    if(status===403||status===409){
      assert.deepEqual(Object.keys(parsed),['error']);assert(!parsed.error.includes(hidden));
      const number=parsed.error.match(/\b[0-9]{6}-[0-9]{6}-[0-9]{6}\b/)[0];
      report.receipts.push({who,operation,lang,status,number,message:parsed.error});save();
    }
    return parsed;
  };
  const access=(who,decision)=>api('admin','permission',{subject:who,projects:project,decision,right:'read'});
  const route=async r=>{if(new URL(r.request().url()).origin!==url.origin){report.network.push('unexpected');return r.abort();}return r.continue();};
  await context.route(/^https?:/i,route);
  async function login(who){
    const p=await context.newPage();p.setDefaultTimeout(6900);
    p.on('pageerror',e=>report.errors.push(e.message));
    await p.goto(url.href);await p.fill('#token',tokens[who]);await p.press('#token','Enter');
    await p.locator('#canvas h1').first().waitFor();
    assert(!((await p.locator('body').innerText()).includes('Separate organization')));
    const prefs=await p.evaluate(()=>[document.documentElement.lang,document.documentElement.dataset.interface,document.documentElement.dataset.themePref,localStorage.getItem('tectum.ui.theme'),localStorage.getItem('edwall.interface.v1')]);
    report.oldProfile.push({lang,who,prefs});assert.deepEqual(prefs,[lang,view,tone==='auto'?'system':tone,tone,view]);return p;
  }
  const observer=await login('observer');
  assert(await observer.isDisabled('#name'));await observer.screenshot({path:join(out,lang+'-reader.png')});
  await observer.close();
  const p=await login('operator');
  const edit=async(name,reason)=>{
    const attr=await p.locator('#attribute option').evaluateAll(all=>all.find(v=>/^UNIT · /.test(v.textContent))?.value);assert(attr);
    await p.selectOption('#attribute',attr);await p.fill('#name',name);await p.fill('#reason',reason);
    await p.press('[data-op=edit]','Enter');await p.locator('#commit:visible').waitFor();return attr;
  };
  async function capture(label) {
    const state=await p.evaluate(()=>{const el=id=>document.getElementById(id);return {name:el('name').value,reason:el('reason').value,unsaved:el('saveState').hasAttribute('data-unsaved'),status:el('saveState').textContent,message:el('message').textContent};});
    report.views.push({lang,label,...state});save();
    await p.screenshot({path:join(out,lang+'-'+label+'.png')});
    fs.writeFileSync(join(out,lang+'-'+label+'.txt'),await p.locator('body').innerText());
    return state;
  }
  const initial=await api('operator','open'), next=ru?'Позиция 001':'Main unit 001', reason='Unit '+lang+' 007';
  const attr=await edit(next,reason);let command;
  await p.route('**/api',async route=>{
    const body=route.request().postDataJSON();if(body.op!=='edit'||command)return route.continue();
    command=body;const res=await route.fetch();const data=await res.body();
    assert.deepEqual(JSON.parse(data),{saved:true});
    report.actions.push({lang,operation:'edit',status:res.status(),bytes:data.length,delivered:data.length-1});
    return route.fulfill({status:200,contentType:'application/json',body:data.subarray(0,-1)});
  });
  await p.press('#commit','Enter');
  await p.locator('#message:visible').waitFor();
  const shown=await capture('truncated');
  assert(shown.unsaved && shown.name===next && shown.reason===reason);
  const stored=await api('operator','open');
  assert.equal(stored.attributes[attr].ru,next);assert.equal(stored.generation,initial.generation+1);
  assert.equal(stored.events.filter(e=>e.reason===reason).length,1);
  await api('operator','edit',command,409);
  const again=await api('operator','open');
  assert.equal(again.generation,stored.generation);assert.deepEqual(again.events,stored.events);
  save();

  assert(shown.message.includes(ru?'Проверьте':'Check'),shown.message);
  assert(!/SyntaxError|Unexpected|JSON|Failed to fetch|Traceback/.test(shown.message));
  await p.close();
  const download={destination:'EDWall-3D',revision:'R2',schemaVersion:'1.1.0',format:'CSV'};
  for (const who of ['observer','operator']){
   const list=await api(who,'list');assert.deepEqual(list.projects.map(x=>x.id),[project]);
   const inventory=await api(who,'inventory',download);assert.equal(Object.keys(inventory.tables).length,23);
   await api(who,'export',download);
   await api(who,'open',{project:hidden},403);await api(who,'export',{...download,project:hidden},403);
  }
  for (const who of ['reviewer','guest'])for(const op of ['open','inventory','export'])await api(who,op,download,403);
  for(const op of ['edit','preview','approved','published'])await api('observer',op,{...command,op,generation:stored.generation},403);
  const person=await login('operator');
  await person.selectOption('#attribute',attr);
  assert.equal(await person.inputValue('#name'),next);
  const candidate=ru?'Не сохранять':'Keep local';
  await person.fill('#name',candidate);await person.fill('#reason','Withdrawn');
  await person.press('[data-op=edit]','Enter');await person.locator('#commit:visible').waitFor();
  await access('operator','deny');
  const done=person.waitForResponse(res=>res.request().method()==='POST'&&res.request().postDataJSON().op==='edit');
  await person.press('#commit','Enter');
  const denied=await done;
  assert.equal(denied.status(),403);
  const message=(await denied.json()).error;
  report.receipts.push({who:'operator',operation:'edit',status:403,lang,message,
    number:message.match(/\b[0-9]{6}-[0-9]{6}-[0-9]{6}\b/)[0]});
  await person.locator('#message:visible').waitFor();
  const refused=await person.locator('#message').innerText();assert.match(refused,ru?/Доступ|доступ/:/Access/);
  assert(await person.locator('#saveState').evaluate(el=>el.hasAttribute('data-unsaved')));
  await person.screenshot({path:join(out,lang+'-denied.png')});
  await person.waitForFunction(()=>!document.querySelector('#canvas h1') && !document.querySelector('#name')?.value,null,{timeout:7000});
  assert(!(await person.locator('body').innerText()).includes(next));
  await person.screenshot({path:join(out,lang+'-cleared.png')});
  for(const op of ['open','export','inventory','edit'])await api('operator',op,download,403);
  await access('operator','reset');
  const fixed=await api('operator','open');
  assert.equal(fixed.attributes[attr].ru,next);assert.equal(fixed.generation,stored.generation);
  assert.deepEqual(fixed.events,stored.events);
  await context.close();save();
 }
 assert(!report.errors.length&&!report.network.length);save();
}
run().catch(e=>{console.error(e);process.exitCode=1;}).finally(async()=>{
 if(browser)await browser.close();server.stdin.end('\n');const [status]=await exit;report.exit=status;save();
 if(!process.exitCode){console.log(python('verify'));assert.equal(status,0);}
});
