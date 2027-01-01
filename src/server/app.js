'use strict';
const el = id => document.getElementById(id);
const article = document.querySelector('article');
const labels = {editor:'[[t:Editor]]', reader:'[[t:Reader]]', reviewer:'[[t:Reviewer]]',
    review:'[[t:Submit for review]]', returned:'[[t:Return]]', approved:'[[t:Approve]]',
    published:'[[t:Publish]]', edit:'[[t:Check changes]]'};
const capacityNames = {Reader:'[[t:Reader]]',Author:'[[t:Author]]',Creator:'[[t:Creator]]',Administrator:'[[t:Administrator]]'};
const states = {review:'[[t:Submitted]]', approved:'[[t:Approved]]', returned:'[[t:Returned]]',
    published:'[[t:Published]]', edit:'[[t:Modification]]'};
// Exchange identifiers stay unchanged in project data and manifests.
function profileLabel(key) {
    return key === 'Synapse' ? '[[t:Basic format]]' : key;
}
function standardFileName(profile, revision, version) {
    const prefix = profile === 'Synapse' ? 'Standard' : profile;
    return prefix + '-' + revision.replace(/[^a-zA-Z0-9_.-]/g, '_') + '-' + version;
}
// Portable account names identify stored events. Only translate their display labels.
function actorLabel(name) {
    return globalThis.standardPortable && ['portable', 'portable-reviewer'].includes(name)
        ? '[[t:Local operator]]' : name;
}
let signedInUser = '';
function ownsCheckout(lock) {
    return !!lock && lock.owner === signedInUser;
}
function syncLaunchPreference(key,value) {
    if(globalThis.standardPortable)return;
    const url=new URL(location.href);
    if(!url.searchParams.has(key))return;
    url.searchParams.set(key,value);
    history.replaceState(history.state,'',url);
}
function launchPreference(name, choices, key) {
    const values = new URLSearchParams(location.search).getAll(name);
    if (values.length === 1 && choices.includes(values[0])) return values[0];
    try { return localStorage.getItem(key); } catch { return null; }
}
(function initTheme(){
    const key='tectum.ui.theme';
    const valid=v=>v==='light'||v==='dark'||v==='system';
    let mode='system';
    const resolve=v=>v==='system'?(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'):v;
    const apply=(v,remember=true)=>{
        mode=valid(v)?v:'system';
        document.documentElement.dataset.theme=resolve(mode);
        document.documentElement.dataset.themePref=mode;
        el('headerTheme').value=mode;
        if(remember)syncLaunchPreference('theme',mode==='system'?'auto':mode);
        if(globalThis.standardPortable) standardPortable.setTheme(mode,remember);
        else if(remember)try{localStorage.setItem(key,mode);}catch{}
    };
    const get=()=>globalThis.standardPortable?standardPortable.getTheme():mode;
    globalThis.tectumTheme={get,apply,resolve};
    el('headerTheme').onchange=event=>apply(event.target.value);
    apply(globalThis.standardPortable ? standardPortable.getTheme()
        : launchPreference('theme', ['auto','light','dark'], key), false);
    try{matchMedia('(prefers-color-scheme: dark)').addEventListener('change',()=>{if(get()==='system')apply('system',false);});}catch{}
})();
const appearanceKey = 'edwall.interface.v1';
const compactHeader = matchMedia('(max-width:900px)');
function projectActionsLayout() {
    el('projectActions').open = !compactHeader.matches || document.documentElement.dataset.appearance!=='atlas';
}
compactHeader.addEventListener('change',projectActionsLayout);
el('moreActions').onclick = event => {
    const button = event.currentTarget;
    button.setAttribute('aria-expanded', String(button.getAttribute('aria-expanded') !== 'true'));
};
const densityKey = 'edwall.studio.density.v1';
const density = el('studioDensity');
try { density.checked = localStorage.getItem(densityKey) === 'compact'; } catch {}
function syncDensity() {
    const root = document.documentElement;
    el('studioDensityLabel').hidden = root.dataset.interface !== 'studio';
    if (root.dataset.interface === 'studio') root.dataset.density = density.checked ? 'compact' : 'normal';
    else delete root.dataset.density;
}
density.onchange = () => {
    syncDensity();
    try { localStorage.setItem(densityKey, document.documentElement.dataset.density); } catch {}
};
function setAppearance(value, remember = true) {
    const mode = ['eims','studio'].includes(value) ? value : 'atlas';
    const root = document.documentElement;
    root.toggleAttribute('data-portable', Boolean(globalThis.standardPortable));
    root.dataset.interface = mode;
    syncDensity();
    el('headerInterface').value = mode;
    if(remember)syncLaunchPreference('ui',mode);
    if (globalThis.standardPortable) standardPortable.setAppearance(mode, remember);
    else if (remember) try { localStorage.setItem(appearanceKey, mode); } catch { /* Optional preference. */ }
}
// The Atlas workbench includes responsive panels, actions and requirement cards in all interfaces.
document.documentElement.dataset.appearance = 'atlas';
projectActionsLayout();
el('headerInterface').onchange = event => setAppearance(event.target.value);
setAppearance(globalThis.standardPortable ? standardPortable.getAppearance()
    : launchPreference('ui', ['atlas','eims','studio'], appearanceKey), false);
let token, current, prepared;
let availableProjects=[], canCreate=false;
function warn(msg) {
    el('message').textContent = msg;
    el('message').hidden = !msg;
}
function cancel() {
    prepared = null;
    el('commit').hidden = el('impact').hidden = true;
}
function conflict() {
    if (el('dialog').open) {
        el('dialog').dataset.conflict = 'yes';
        el('problem').textContent = '[[t:Version conflict. Copy your changes and refresh the model]].';
        el('submit').disabled = el('again').disabled = true;
    }
    cancel();
    for (const b of el('actions').children) b.disabled = true;
    warn('[[t:Conflict. The project has changed. Copy your edits and click]] "[[t:Refresh]]".');
}
async function send(path, options) {
    if(globalThis.standardPortable)return standardPortable.request(path, options);
    try{return await fetch(path, options);}
    catch(error){
        if(error.name==='AbortError')throw error;
        throw Error('[[t:No reply from Standard. Check your connection and the latest changes before trying again.]]');
    }
}
function incompleteReply(status){
    return Object.assign(Error('[[t:The reply from Standard was incomplete. Check the latest changes before trying again.]]'),{status});
}
async function readReply(res,binary=false) {
    // The connection can close after a successful status and before the body reaches us.
    try {
        return binary ? await res.blob() : await res.json();
    } catch(error) {
        if(error.name==='AbortError')throw error;
        throw incompleteReply(res.status);
    }
}
// Only an unanswered action in this form can reuse a key. The body is never persisted.
const pendingRequests = new Map();
const repeatable = new Set(['create','demo','composeCopy','copyFile','attach','jobStart',
    'saveWork','permission','placePermission','team','join','leave','folder','renameFolder','link']);
document.addEventListener('close', event => {
    const notice = event.target.querySelector?.('[data-action-message]');
    if (notice) notice.hidden = true;
    for (const [op, pending] of pendingRequests) {
        if (pending.dialog === event.target) pendingRequests.delete(op);
    }
}, true);
function attemptFor(data, body) {
    if (globalThis.standardPortable || !(repeatable.has(data.op) ||
            data.op === 'ismApply' && ['new','copy'].includes(data.mode))) return;
    const dialog = document.querySelector('dialog[open]');
    const old = pendingRequests.get(data.op);
    if (old && old.body === body && old.dialog === dialog) return old;
    const key = Array.from(crypto.getRandomValues(new Uint8Array(16)),
        value => value.toString(16).padStart(2,'0')).join('');
    const attempt = {body, key, dialog};
    pendingRequests.set(data.op, attempt);
    return attempt;
}
async function api(data, path='/api') {
    const body = JSON.stringify(data);
    const headers = {'X-Soma-Language':document.documentElement.lang,
        'Content-Type':'application/json', Authorization:'Bearer ' + token};
    const attempt = attemptFor(data, body);
    if (attempt) headers['Idempotency-Key'] = attempt.key;
    const res = await send(path, {method:'POST', headers, body});
    const value = await readReply(res);
    if (attempt && res.ok && !value?.id && value?.saved !== true) throw incompleteReply(res.status);
    if (attempt && pendingRequests.get(data.op) === attempt && res.status < 500)
        pendingRequests.delete(data.op);
    if (res.status === 409 && !attempt) conflict();
    if (!res.ok) throw Object.assign(Error(value.error),{status:res.status});
    return value;
}
const run = fn => async event => {
    event?.preventDefault();
    const dialog = event?.currentTarget?.closest?.('dialog');
    const notice = dialog?.querySelector('[data-action-message]');
    if (notice) notice.hidden = true;
    try { await fn(); } catch (e) {
        if (!notice || !dialog.open) return warn(e.message);
        notice.textContent = e.message;
        notice.hidden = false;
        notice.scrollIntoView({block:'nearest'});
    }
};
  function projectPicker(host,name,connection,ru){
    const select=document.createElement("select"),label=document.createElement("label");
    label.textContent=ru?"\u041f\u0440\u043e\u0435\u043a\u0442 ":"Project ";
    const current=connection?.id||"";
    select.append(new Option([name,connection?.scope].filter(Boolean).join(" \xb7 "),current));
    const targets=new Map();
    for(const entry of connection?.projects||[]){
      if(entry.id===current)continue;
      const url=new URL(entry.url);
      if(url.protocol!=="https:"&&!(url.protocol==="http:"&&url.hostname==="127.0.0.1"))continue;
      targets.set(entry.id,url.href);
      select.append(new Option(entry.project+" \xb7 "+entry.scope,entry.id));
    }
    select.onchange=()=>{
      const target=targets.get(select.value);
      select.value=current;
      if(target)location.assign(target);
    };
    label.append(select);host.append(label);
    return select;
  }
  function makeDossiers(){
  const field=(v,limit)=>typeof v==="string"&&v.length>0&&v.length<=limit;
  function compile(rule) {
    const expr=rule.expression;
    if (!field(expr,240) || expr[0]!=="^" || !expr.endsWith("$") || (rule.limitation && rule.limitation!=="\\N") ||
        (rule.dialect && rule.dialect!=="ECMAScript") || (rule.match_mode && rule.match_mode!=="full")) return null;
    const insensitive=[false,"false",0].includes(rule.case_sensitive);
    const sequence=[];
    let source=expr.slice(1,-1),min=0;
    while(source) {
      const atom=/^(\[[\p{L}\p{N}_\-.\/:]+\]|\\[dws.\-\/:_]|[\p{L}\p{N}_\-/:])(\?|\+|\*|\{(\d{1,3})(?:,(\d{0,3}))?\})?/u.exec(source);
      if (!atom) return null;
      const lower=["?","*"].includes(atom[2])?0:Number(atom[3]||1);
      const upper=atom[4]==="" || ["+","*"].includes(atom[2])?128:Number(atom[4]||atom[3]||1);
      if (upper<lower || upper>128 || !upper || sequence.length+upper>512) return null;
      let re;
      // The token above is exactly one literal, escape or flat character class.
      try {re=new RegExp("^(?:"+atom[1]+")$",insensitive?"iu":"u");} catch {return null;}
      for(let j=0;j<upper;j++) sequence.push({re,optional:j>=lower});
      min+=lower;
      source=source.slice(atom[0].length);
    }
    if(!min || min>128) return null;
    return {min,max:sequence.length,sequence};
  }
  function distance(word,rule,cap) {
    if(word.length<rule.min-cap || word.length>rule.max+cap) return cap+1;
    let a=new Uint16Array(word.length+1),b=new Uint16Array(a.length);
    for(let i=0;i<a.length;i++)a[i]=i;
    for(const {re,optional} of rule.sequence) {
      const cost=optional?0:1;
      b[0]=a[0]+cost;
      let best=b[0];
      for(let i=1;i<a.length;i++) {
        b[i]=Math.min(a[i]+cost,b[i-1]+1,a[i-1]+Number(!re.test(word[i-1])));
        if(b[i]<best)best=b[i];
      }
      if(best>cap)return best;
      [a,b]=[b,a];
    }
    return a[word.length];
  }
  // This is a read-only projection. No proof or decision is copied to another
  // document or revision. Absent sources stay unknown until a snapshot arrives.
  function dossier(state,sources={}){
    const map=new Map(),byObject=new Map();
    function get(tag){
      if(!map.has(tag))map.set(tag,{tag,links:[],history:[],attributes:[],issues:[],rules:[],required:[],missing:[],aliases:[]});
      return map.get(tag);
    }
    const std=sources.Standard?.data,model=sources["3D"]?.data,delivery=sources.Handover?.data;
    const rules=std?.rules;
    const timeline=projectTimeline(state);
    for(const e of state.events)get(e.tag).history.push(e);
    for(const row of timeline.leaves){
      const p=get(row.tag),edition=timeline.editions.get(timeline.byId.get(row.id));
      p.links.push({...row,number:edition?.number||row.document,publication:edition?.publication});
    }
    for(const asset of model?.records||[]){
      const p=get(asset.tag);
      p.model=asset;
      p.attributes.push(...(asset.properties||[]).map(a=>({...a,source:"3D"})));
      for(const id of asset.ids){
        if(!byObject.has(id))byObject.set(id,new Set());
        byObject.get(id).add(p.tag);
      }
    }
    for(const tag of delivery?.tags||[])get(tag).delivery=true;
    for(const entry of delivery?.entries||[]){
      const p=get(entry.tag);
      p.classId=entry.classId;p.retired=entry.retired;
      p.attributes.push(...entry.properties.map(a=>({...a,source:"Handover"})));
    }
    const classes=new Map((rules?.classes||[]).map(c=>[c.id,c]));
    const requirements=new Map();
    for(const att of rules?.required||[]){
      if(!requirements.has(att.classId))requirements.set(att.classId,[]);
      requirements.get(att.classId).push(att);
    }
    const masks=(rules?.masks||[]).map(m=>({...m,rule:compile(m)})).filter(m=>m.rule);
    for(const p of map.values()){
      const add=(en,ru)=>p.issues.push([en,ru]);
      const active=p.links.filter(e=>!e.historic&&e.action!=="remove"&&e.module!=="3D");
      const approved=active.filter(e=>!e.conflict&&e.action==="confirm");
      if(active.length&&model&&!p.model)add("Missing from model","\u041d\u0435\u0442 \u0432 \u043c\u043e\u0434\u0435\u043b\u0438");
      if(p.model&&delivery&&!p.delivery)add("Missing from delivery register","\u041d\u0435\u0442 \u0432 \u0440\u0435\u0435\u0441\u0442\u0440\u0435 \u043f\u0435\u0440\u0435\u0434\u0430\u0447\u0438");
      if(p.model&&p.model.ids.length>1)add("Several model objects","\u041d\u0435\u0441\u043a\u043e\u043b\u044c\u043a\u043e \u043e\u0431\u044a\u0435\u043a\u0442\u043e\u0432 \u043c\u043e\u0434\u0435\u043b\u0438");
      if(p.model)for(const id of p.model.ids)for(const code of byObject.get(id))
        if(code!==p.tag&&!p.aliases.includes(code))p.aliases.push(code);
      if(p.aliases.length)add("Object has other tags","\u0423 \u043e\u0431\u044a\u0435\u043a\u0442\u0430 \u0435\u0441\u0442\u044c \u0434\u0440\u0443\u0433\u0438\u0435 \u043e\u0431\u043e\u0437\u043d\u0430\u0447\u0435\u043d\u0438\u044f");
      if(p.retired&&active.length)add("Document refers to a retired asset","\u0421\u0441\u044b\u043b\u043a\u0430 \u043d\u0430 \u0432\u044b\u0432\u0435\u0434\u0435\u043d\u043d\u043e\u0435 \u043e\u0431\u043e\u0440\u0443\u0434\u043e\u0432\u0430\u043d\u0438\u0435");
      if(active.some(r=>r.conflict))add("Conflicting decisions","\u041f\u0440\u043e\u0442\u0438\u0432\u043e\u0440\u0435\u0447\u0438\u0432\u044b\u0435 \u0440\u0435\u0448\u0435\u043d\u0438\u044f");
      if(active.some(r=>r.action==="reject"))add("Review remarks","\u0415\u0441\u0442\u044c \u0437\u0430\u043c\u0435\u0447\u0430\u043d\u0438\u044f");
      if((p.model||p.delivery)&&!approved.length)add("No current approved link","\u041d\u0435\u0442 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0451\u043d\u043d\u043e\u0439 \u0441\u0432\u044f\u0437\u0438 \u0432 \u0434\u0435\u0439\u0441\u0442\u0432\u0443\u044e\u0449\u0435\u0439 \u0440\u0435\u0434\u0430\u043a\u0446\u0438\u0438");
      if(rules&&active.some(e=>e.publication&&e.publication!==rules.publication))
        add("Recheck after Standard change","\u041f\u0435\u0440\u0435\u043f\u0440\u043e\u0432\u0435\u0440\u0438\u0442\u044c \u043f\u043e\u0441\u043b\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u044f Standard");
      p.standard=std?.revision;
      p.deliveryRevision=delivery?.revision;
      p.className=classes.get(p.classId)?.name||p.classId;
      if(p.tag.length<=128)for(const m of masks){
        if(p.tag.length<m.rule.min||p.tag.length>m.rule.max||distance(p.tag,m.rule,0))continue;
        p.rules.push({code:classes.get(m.classId)?.code||m.classId,expression:m.expression,classId:m.classId});
      }
      if(p.classId&&p.rules.length&&!p.rules.some(m=>m.classId===p.classId))
        add("Matches another class","\u0421\u043e\u043e\u0442\u0432\u0435\u0442\u0441\u0442\u0432\u0443\u0435\u0442 \u043c\u0430\u0441\u043a\u0435 \u0434\u0440\u0443\u0433\u043e\u0433\u043e \u043a\u043b\u0430\u0441\u0441\u0430");
      const values=new Map();
      const norm=v=>String(v).trim().toLowerCase();
      for(const att of p.attributes){
        if(!String(att.value??"").trim())continue;
        const key=norm(att.attributeId);
        if(!values.has(key))values.set(key,new Set());
        values.get(key).add(norm(att.value)+" "+norm(att.unit||""));
      }
      if([...values.values()].some(v=>v.size>1))add("Inconsistent values or units","\u0420\u0430\u0441\u0445\u043e\u0436\u0434\u0435\u043d\u0438\u0435 \u0437\u043d\u0430\u0447\u0435\u043d\u0438\u0439 \u0438\u043b\u0438 \u0435\u0434\u0438\u043d\u0438\u0446");
      const ids=p.classId?[p.classId]:[...new Set(p.rules.map(m=>m.classId))];
      if(ids.length===1)p.required=requirements.get(ids[0])||[];
      p.missing=p.required.filter(a=>!values.has(norm(a.id))&&!values.has(norm(a.name)));
      if(p.missing.length)add("Missing required properties","\u041d\u0435 \u0437\u0430\u043f\u043e\u043b\u043d\u0435\u043d\u044b \u043e\u0431\u044f\u0437\u0430\u0442\u0435\u043b\u044c\u043d\u044b\u0435 \u0445\u0430\u0440\u0430\u043a\u0442\u0435\u0440\u0438\u0441\u0442\u0438\u043a\u0438");
      p.ready=!!p.delivery&&!!approved.length&&!p.issues.length&&!!rules&&!!p.model;
    }
    return map;
  }
  function showDossier(target,p,ru,go={}){
    const tr=(en,local)=>ru?local:en;
    target.replaceChildren();
    const line=(title,values)=>{
      const div=document.createElement("p"),b=document.createElement("strong");
      b.textContent=title+"  ";div.append(b,values.filter(x=>x!==null&&x!==undefined&&x!=="").join(" \xb7 ")||"\u2014");
      target.append(div);return div;
    };
    const action=(node,text,fn)=>{
      const b=document.createElement("button");b.type="button";b.textContent=text;b.onclick=fn;node.append(" ",b);
    };
    const a=p.model;
    const head=line(p.tag,[a?.name,p.className,a?.class,a?.system,a?.storey]);
    if(a&&go.model)action(head,tr("Show in 3D","\u041f\u043e\u043a\u0430\u0437\u0430\u0442\u044c \u0432 3D"),()=>go.model(p.tag));
    line("3D",[...(a?.ids||[]),...p.aliases]);
    line("Standard",[p.standard,...p.rules.map(r=>r.code+" "+r.expression)]);
    if(p.required.length)line(tr("Required","\u041e\u0431\u044f\u0437\u0430\u0442\u0435\u043b\u044c\u043d\u044b\u0435"),p.required.map(r=>r.name+(r.stage?" \xb7 "+r.stage:"")));
    for(const v of p.attributes)line(v.attributeId,[v.value,v.unit,v.source]);
    if(p.missing.length)line(tr("Missing","\u041d\u0435 \u0437\u0430\u043f\u043e\u043b\u043d\u0435\u043d\u043e"),p.missing.map(r=>r.name));
    line("Handover",[p.deliveryRevision,p.ready?tr("Checks passed","\u0421\u0432\u0435\u0440\u043a\u0430 \u043f\u0440\u043e\u0439\u0434\u0435\u043d\u0430"):
      p.delivery?tr("Check readiness","\u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u0433\u043e\u0442\u043e\u0432\u043d\u043e\u0441\u0442\u044c"):tr("No delivery record","\u041d\u0435\u0442 \u0437\u0430\u043f\u0438\u0441\u0438 \u043e \u043f\u0435\u0440\u0435\u0434\u0430\u0447\u0435")]);
    for(const reason of p.issues)line("\u26a0",[reason[Number(ru)]]);
    for(const e of p.links){
      const node=line(e.number,[e.revision||e.sha256?.slice(0,10),e.number!==e.document?e.document:"",e.page?tr("p. ","\u0441\u0442\u0440. ")+e.page:"",
        e.historic?tr("Earlier revision","\u041f\u0440\u0435\u0434\u044b\u0434\u0443\u0449\u0430\u044f \u0440\u0435\u0432\u0438\u0437\u0438\u044f"):"",e.note]);
      if(go.pdf&&e.page)action(node,tr("Open page","\u041e\u0442\u043a\u0440\u044b\u0442\u044c \u0441\u0442\u0440\u0430\u043d\u0438\u0446\u0443"),()=>go.pdf(e));
    }
    const actions={confirm:["Accepted","\u041f\u0440\u0438\u043d\u044f\u0442\u043e"],reject:["Rejected","\u041e\u0442\u043a\u043b\u043e\u043d\u0435\u043d\u043e"],remove:["Removed","\u0423\u0434\u0430\u043b\u0435\u043d\u043e"],
      found:["Found","\u041d\u0430\u0439\u0434\u0435\u043d\u043e"],linked:["Linked","\u0421\u0432\u044f\u0437\u0430\u043d\u043e"]};
    const history=document.createElement("details"),summary=document.createElement("summary");
    summary.textContent=tr("Decision history","\u0418\u0441\u0442\u043e\u0440\u0438\u044f \u0440\u0435\u0448\u0435\u043d\u0438\u0439")+" \xb7 "+p.history.length;
    history.append(summary);
    for(const e of p.history){
      const row=document.createElement("p");
      row.textContent=[e.document,e.revision,e.module,e.at,e.author,actions[e.action]?.[Number(ru)],e.note].filter(Boolean).join(" \xb7 ");
      history.append(row);
    }
    target.append(history);
  }
  function catalogPanel(parent,load,ru,go={}){
    const panel=document.createElement("details"),summary=document.createElement("summary");
    const tr=(en,local)=>ru?local:en;
    summary.textContent=tr("Tag passports and checks","\u041f\u0430\u0441\u043f\u043e\u0440\u0442\u0430 \u0442\u0435\u0433\u043e\u0432 \u0438 \u0441\u0432\u0435\u0440\u043a\u0430");
    panel.append(summary);parent.append(panel);
    panel.ontoggle=()=>{
      if(!panel.open)return;
      const map=load(),search=document.createElement("input"),toggle=document.createElement("input");
      const filter=document.createElement("label"),list=document.createElement("div"),detail=document.createElement("div");
      search.placeholder=tr("Search by tag","\u041f\u043e\u0438\u0441\u043a \u043f\u043e \u0442\u0435\u0433\u0443");search.type="search";search.setAttribute("aria-label",search.placeholder);
      toggle.type="checkbox";filter.append(toggle,tr(" With issues"," \u0421 \u0437\u0430\u043c\u0435\u0447\u0430\u043d\u0438\u044f\u043c\u0438"));
      const entries=Array.from(map.values());
      summary.textContent=tr("Tag passports and checks","\u041f\u0430\u0441\u043f\u043e\u0440\u0442\u0430 \u0442\u0435\u0433\u043e\u0432 \u0438 \u0441\u0432\u0435\u0440\u043a\u0430")+" \xb7 "+entries.length+" \xb7 \u26a0 "+entries.filter(p=>p.issues.length).length;
      const render=()=>{
        list.replaceChildren();detail.replaceChildren();
        for(const p of entries.filter(p=>(!toggle.checked||p.issues.length)&&p.tag.toLowerCase().includes(search.value.trim().toLowerCase())).slice(0,50)){
          const b=document.createElement("button");b.type="button";b.textContent=p.tag+(p.issues.length?" \u26a0 "+p.issues.length:"");
          b.onclick=()=>showDossier(detail,p,ru,go);list.append(b," ");
        }
        if(!list.childElementCount)list.textContent=tr("No matches","\u0421\u043e\u0432\u043f\u0430\u0434\u0435\u043d\u0438\u0439 \u043d\u0435\u0442");
      };
      search.oninput=toggle.onchange=render;render();
      panel.replaceChildren(summary,search,filter,list,detail);
    };
  }

    return {dossier,showDossier,catalogPanel};
  }
  const passports=makeDossiers();

function projectTimeline(state){
  const byId=new Map(),editions=new Map(),tips=new Map(),latest=new Map();
  for(const item of state.editions||[]){
    const key=JSON.stringify([item.document,item.revision,item.sha256,item.publication]);
    editions.set(key,item);
    const prior=latest.get(item.number);
    if(!prior||item.revision.localeCompare(prior.revision,'en',{numeric:true})>0||
       (item.revision===prior.revision&&item.at>prior.at))latest.set(item.number,item);
  }
  for(const e of state.events){
    if(e.parent)byId.set(e.id,byId.get(e.parent));
    else if(e.id.startsWith('review-pdf:')){
      try{byId.set(e.id,JSON.stringify([e.document,e.revision,e.sha256,JSON.parse(e.id.slice(11))[4]]));}catch{}
    }
    tips.delete(e.parent);tips.set(e.id,e);
  }
  const leaves=Array.from(tips.values(),e=>{
    const item=editions.get(byId.get(e.id));
    return {...e,historic:item&&latest.get(item.number)!==item};
  });
  return {editions,byId,leaves};
}
function showAttribute() {
    cancel();
    const a = current.attributes[el('attribute').value];
    if(current.actions.includes('edit'))el('reason').value='';
    el('name').value = a?.ru || '';
    for (const k of ['definition','length','example']) el(k).value = a?.[k] || '';
    el('fields').disabled = !a || !current.actions.includes('edit');
    el('length').disabled = !['text','asciiDigits'].includes(a?.kind);
    el('format').textContent = a ? [current.kinds[a.kind],a.unit,a.low,a.high].filter(Boolean).join(' · ') : '[[t:No attributes]]';
    el('more').hidden = !a;
    const edit=el('actions').querySelector('[data-op=edit]');
    if(edit)edit.hidden=!a;
    el('origin').textContent = a ? originName(el('attribute').value) : '';
    markSelection();
    el('uses').hidden=!a;
    updateRequirementCard();
    if(typeof discovery!=='undefined')discovery.attribute();
}
const historyCodes=new WeakMap();
function decisionHistory(diff, project) {
    if(!diff?.requirements||Object.keys(diff).some(group=>!['requirements','assignments'].includes(group)))return;
    if(!historyCodes.has(project))historyCodes.set(project,new Map(project.catalog.classes.map(c=>[c.id,c.code])));
    const codes=historyCodes.get(project);
    const fields=project.model;
    const describes=cell=>cell?[project.states[cell.state],policyLabel(cell.evidencePolicy),
        actorLabel(cell.author),cell.reason].filter(Boolean).join(' · '):'—';
    const assignment=row=>row?[fields.disciplines[row.discipline],fields.sources[row.source]].filter(Boolean).join(' · '):'—';
    const lines=[];
    for(const [key,change] of entries(diff.requirements)){
        const [obj,attr,stage]=key.split('/');
        lines.push([codes.get(obj),fields.attributes[attr]?.code,fields.stages[stage]].filter(Boolean).join(' · '),
            '[[t:Before]] · '+describes(change.before),'[[t:After]] · '+describes(change.after));
    }
    for(const [key,change] of entries(diff.assignments)){
        const [attr,stage]=key.split('/');
        lines.push([fields.attributes[attr]?.code,fields.stages[stage]].filter(Boolean).join(' · '),
            '[[t:Before]] · '+assignment(change.before),'[[t:After]] · '+assignment(change.after));
    }
    return lines.join('\n');
}
function details(title, value) {
    const d = document.createElement('details'), summary = document.createElement('summary');
    summary.textContent = title;
    const body = document.createElement('pre');
    body.textContent = decisionHistory(value?.diff,current) ?? attributeHistory(value) ?? JSON.stringify(value, null, 2);
    d.append(summary, body);
    return d;
}
function attributeHistory(change) {
    if(!change?.attribute||!change.before||!change.after)return;
    const lines=['[[t:Attribute]] · '+change.before.code];
    // Direct edits store both complete snapshots, including the internal record ID.
    // Show the changed fields and preserve the original event for comparisons.
    for(const field of ['ru','definition','length','example']){
        const before=change.before[field],after=change.after[field];
        if(before===after)continue;
        lines.push(fieldTitles[field]+(field==='ru'?' RU':''),
            '[[t:Before]] · '+(before||'[[t:Empty]]'),'[[t:After]] · '+(after||'[[t:Empty]]'));
    }
    return lines.join('\n');
}
let refreshSerial=0;
async function refresh(preferred,{discard=false,applied=null}={}) {
    if(el('palette')?.open)el('palette').close();
    const serial=++refreshSerial;
    const previous = preferred || el('projects').value, prior=current, attr = el('attribute').value;
    const {user, projects, create, teaching, reference, register, capacity:role} = await api({op:'list'});
    if(serial!==refreshSerial)return;
    el('sampleGuide').hidden = true;
    availableProjects=projects;
    capacity=role;
    el('manageAccess').hidden=role!=='Administrator';
    canCreate=create;
    el('newProject').hidden = !create;
    if (el('sampleProject')) el('sampleProject').hidden = !create;
    if (el('openPalette')) el('openPalette').hidden = false;
    el('viewFile').hidden = !create&&!projects.some(p=>p.role!=='reviewer');
    el('importDefinitions').hidden = !create;
    el('emptyWorkspace').hidden = !!projects.length || !!register;
    el('personalRegister').hidden = !register;
    if(register) {
        await renderRegister(register);
        if (!projects.length) el('openPalette').hidden = el('regQuery').closest('.line').hidden;
    }
    el('emptyActions').hidden = !create;
    el('emptyAccess').hidden = create;
    el('bar').hidden = !projects.length;
    el('projects').hidden = !projects.length;
    el('navigation').hidden = !projects.length || !prior;
    // The project list arrives first. Model actions need the open response.
    if (projects.length && !prior) {
        for (const field of el('bar').children) field.hidden = field.id !== 'title' && field.id !== 'refresh';
        el('title').textContent = '[[t:Opening]]…';
    }
    document.body.dataset.demo = teaching ? 'yes' : '';
    warn('');
    el('login').hidden = true;
    el('token').value = '';
    el('workspace').hidden = el('exit').hidden = false;
    signedInUser = user;
    el('identity').textContent = actorLabel(user);
    const labelsSeen = new Set();
    const duplicates = new Set();
    for (const project of projects) {
        const label = project.name + ' · ' + project.revision;
        if (labelsSeen.has(label)) duplicates.add(label);
        labelsSeen.add(label);
    }
    const items = projects.map(project => {
        const label = project.name + ' · ' + project.revision;
        return new Option(duplicates.has(label) ? label + ' · ' + project.id.slice(0, 8) : label, project.id);
    });
    if(reference)items.unshift(new Option('CFIHOS Extended 2.0.0 · [[t:Reference]]',reference));
    el('projects').replaceChildren(...items);
    if (!projects.length) {
        discovery.clear();
        current=null;
        el('work').hidden=article.hidden=true;
        el('reason').value='';
        updateSaveState();
        return;
    }
    el('projects').value = items.some(p => p.value === previous) ? previous : projects[0].id;
    let project = el('projects').value, p;
    try {
        if(project===reference)el('title').textContent='[[t:Opening]] CFIHOS Extended…';
        p = await api({op:'open', project});
    } catch(error) {
        if(project!==reference || project!==el('projects').value)throw error;
        warn(error.message);
        project=el('projects').value=projects[0].id;
        resetStudio();
        p=await api({op:'open',project});
    } finally {
        if (!prior && serial===refreshSerial) el('title').textContent = '';
    }
    if (serial!==refreshSerial || project !== el('projects').value) return;
    if (!prior) {
        for (const field of el('bar').children) field.hidden = false;
        el('navigation').hidden = false;
    }
    const keep=!discard && p.id===prior?.id && p.actions.includes('edit') &&
        p.lock?.started===prior.lock?.started && p.lock?.owner===prior.lock?.owner;
    // Keep the old form intact until the write and both readbacks have succeeded.
    if(keep && applied?.op==='edit')discovery.saved(applied);
    discovery.clear(keep);
    current = p;
    el('importDefinitions').hidden = !Object.keys(ismModes(p)).length;
    management.work(p);
    el('usePart').hidden=el('useAll').hidden=!p.reference||!create;
    for(const button of el('bar').querySelectorAll('[data-page]'))button.hidden=!!p.reference;
    for(const id of ['totals','attachments','jobs'])el(id).hidden=!!p.reference;
    el('workflow').hidden=!!p.reference;
    const editions = p.events.filter(e => e.state === 'published').map(e => e.revision);
    el('inventory').disabled = p.role === 'reviewer' || !editions.length;
    el('edition').replaceChildren(...editions.reverse().map(r => new Option(r,r)));
    initComparison(editions);
    resetExchange();
    document.getElementById('tag-passports')?.remove();
    if(p.linkSources){
        const node=document.createElement('section');
        node.id='tag-passports';
        el('context').after(node);
        const con=p.linkSources.connection;
        if(con?.projects?.length)projectPicker(node,con.project,con,document.documentElement.lang==='ru');
        const state=p.linkSources.Audit?.data||{events:[]};
        passports.catalogPanel(node,()=>passports.dossier(state,p.linkSources),document.documentElement.lang==='ru');
    }
    el('title').textContent = p.name + ' / ' + p.revision + ' · ' + p.state;
    el('context').textContent = labels[p.role] + (p.role==='reviewer'?'':' · '+(capacityNames[capacity]||capacity)) + ' · [[t:version]] ' + p.generation + (teaching ? ' · [[t:Training installation]]' : '');
    if(p.reference)el('context').textContent='[[t:Read only]] · '+p.catalog.classes.length+' [[t:classes]] · '+Object.keys(p.attributes).length+' [[t:attributes]]';
    const localReview=Boolean(globalThis.standardPortable);
    el('assignment').hidden=localReview;
    el('approvalNotice').hidden=!localReview;
    el('assignment').textContent = localReview?'':'[[t:Reviewer]] · ' + (p.reviewer || '[[t:unassigned]]');
    el('attribute').replaceChildren(...Object.entries(p.attributes).map(([id,a]) => new Option(a.code + ' · ' + a.ru,id)));
    if(discovery.dirty())for(const option of el('attribute').options)discovery.markPending(option);
    if (p.id===prior?.id && p.attributes[attr]) el('attribute').value = attr;
    showAttribute();
    el('reason').value = '';
    el('basis').hidden = !p.actions.length;
    el('events').replaceChildren(...p.events.slice().reverse().map(e => {
        const li = document.createElement('li');
        li.dataset.eventState=e.state;
        const summary=document.createElement('strong'), timestamp=document.createElement('time');
        const rationale=document.createElement('p');
        const author=actorLabel(e.author);
        summary.textContent=[e.revision,states[e.state],author].join(' · ');
        timestamp.dateTime=e.time;
        timestamp.textContent=e.time;
        rationale.textContent=e.reason;
        li.append(summary,'\n',timestamp,'\n',rationale);
        if (e.changes) li.append(details('[[t:Before and after]]', e.changes));
        return li;
    }));
    el('publishSummary').hidden=!p.actions.includes('published');
    el('publishSummary').textContent=[p.name,p.revision,'[[t:Classes]] '+p.catalog.classes.length,
        '[[t:Attributes]] '+Object.keys(p.attributes).length,'[[t:Profiles]] '+Object.keys(p.model.profiles||{}).map(profileLabel).join(', ')].join(' · ');
    el('actions').replaceChildren(...p.actions.map(op => {
        const b = document.createElement('button');
        b.textContent = labels[op];
        b.dataset.op = op;
        if (op === 'edit' && !Object.keys(p.attributes).length) b.hidden = true;
        b.onclick = run(async () => {
            const data = {op, project, generation:p.generation, reason:el('reason').value};
            if (op !== 'edit') return save(data);
            for (const k of ['attribute','name','definition','length','example']) data[k] = el(k).value;
            const result = await api({...data, op:'preview'});
            if (current !== p || Object.keys(data).some(k => el(k) && el(k).value !== data[k])) return;
            warn('');
            prepared = data;
            el('impact').textContent = result.impact || '[[t:No mask changes]].';
            el('impact').hidden = el('commit').hidden = false;
        });
        return b;
    }));
    article.hidden = false;
    initStudio();
    management.versions(p);
    discovery.init();
    updateSaveState();
}
el('emptyNew').onclick=()=>el('newProject').click();
el('emptySample').onclick=()=>el('sampleProject').click();
function updateSaveState(){
    const status=el('saveState'), count=discovery.pendingCount();
    const pending=count>0||!!el('reason').value;
    status.hidden=!current||current.reference;
    status.toggleAttribute('data-unsaved',pending);
    status.textContent=pending?'[[t:Unsaved changes]]'+(count>1?' · '+count:''):
        current?.actions.includes('edit')?'[[t:Saved]]':'[[t:Read only]]';
    const pendingButton=el('pendingAttribute');
    pendingButton.hidden=!count;
    const controls=el(!el('work').hidden && current?.actions.includes('edit')?'workSaveControls':'saveControls');
    if(status.parentElement!==controls)controls.append(status,pendingButton);
}
el('pendingAttribute').onclick=()=>discovery.focusPending();
function hasPendingEdits() {
    return discovery.dirty() || !!el('reason').value || (el('dialog').open && !el('submit').hidden);
}
function canLeaveForm(){
    if(!hasPendingEdits())return true;
    warn(discovery.dirty()?'[[t:Unsaved edits remain. Use Check changes and Save changes for each marked attribute before continuing.]]':'[[t:A form is still open. Save or discard the current edits first.]]');
    if(discovery.dirty()){
        if(el('fields').getClientRects().length && discovery.isPending(el('attribute').value))el('name').focus();
        else discovery.focusPending();
    }
    else if(!el('dialog').open) el('reason').focus();
    return false;
}
let saving=false, leaving=false;
async function save(data) {
    if(!data||saving||!current||data.project!==current.id)return;
    if(data.op!=='edit'&&discovery.dirty())return canLeaveForm();
    saving=true;
    el('commit').disabled=true;
    for(const button of el('work').querySelectorAll('button'))button.disabled=true;
    try{
        const receipt=await api(data);
        if(receipt?.saved!==true)throw incompleteReply(200);
        if(current?.id===data.project)await refresh(data.project,{applied:data});
    }finally{
        saving=false;
        el('commit').disabled=false;
        for(const button of el('work').querySelectorAll('button'))button.disabled=false;
    }
}
el('login').onsubmit = run(async () => { pendingRequests.clear(); token = el('token').value.trim(); await refresh(); });
document.addEventListener('DOMContentLoaded', () => {
if (globalThis.standardPortable) return;
// A failed script download can still trigger DOMContentLoaded. Keep sign-in
// disabled and leave the recovery instructions visible on a partial page.
try {
    if(![initStudio, rowEditor, registerNames, dependencies, relationships, management, discovery].every(Boolean))return;
} catch (error) {
    if(error instanceof ReferenceError)return;
    throw error;
}
el('startupNotice').hidden=true;
el('token').disabled=el('login').querySelector('button').disabled=false;
const resume = sessionStorage.getItem('soma.resume');
sessionStorage.removeItem('soma.resume');
if (resume && !location.hash) {
    run(async () => {
        const {ticket, project, view, generation} = JSON.parse(resume);
        token = ticket;
        token = (await api({op:'resume'})).token;
        await refresh(project);
        if(view&&current?.id===project&&generation===current.generation)relationships.resume(view);
    })();
} else if (location.hash.startsWith('#open=')) {
    token = location.hash.slice(6);
    history.replaceState(null, '', '/');
    run(async () => {
        const login=await api({op:'redeem'});
        token=login.token;
        await refresh(login.project);
    })();
}
});
el('settings').onclick = () => {
    el('language').value = document.documentElement.lang;
    if (el('theme')) el('theme').value = globalThis.tectumTheme.get();
    el('appearance').value = document.documentElement.dataset.interface;
    el('preferences').showModal();
};
el('cancelLanguage').onclick = () => el('preferences').close();
el('saveLanguage').onclick = run(async () => {
    const code = el('language').value;
    if (code !== document.documentElement.lang && !confirmLeaveModel()) return;
    if (el('theme') && el('theme').value !== globalThis.tectumTheme.get()) globalThis.tectumTheme.apply(el('theme').value);
    if (el('appearance').value !== document.documentElement.dataset.interface) setAppearance(el('appearance').value);
    el('preferences').close();
    if (code === document.documentElement.lang) return;
    if(globalThis.standardPortable) {
        standardPortable.changeLanguage(code,current?{project:current.id,generation:current.generation,view:relationships.save()}:null);
        return;
    }
    if (!el('login').hidden) token = null;
    if (token) {
        const {ticket} = await api({op:'switchLanguage'});
        sessionStorage.setItem('soma.resume',JSON.stringify({ticket,project:current?.id,generation:current?.generation,view:current?relationships.save():null}));
    }
    leaving=true;
    syncLaunchPreference('lang',code);
    document.cookie = 'soma_ui='+code+'; Path=/; Max-Age=31536000; SameSite=Strict';
    location.reload();
});
el('exit').onclick = () => globalThis.standardPortable ? standardPortable.close() : location.reload();
function confirmLeaveModel() {
    if(saving)return false;
    return !hasPendingEdits() || confirm('[[t:Discard unsaved changes?]]');
}

async function switchModel(id) {
    if (!confirmLeaveModel()) {
        if (current) el('projects').value = current.id;
        return;
    }
    resetStudio();
    await refresh(id,{discard:true});
}

function startSampleGuide() {
    const pump = current.catalog.classes.find(c => c.role === 'tag' && c.code === 'PUMP');
    if (!pump) return;
    const guide = el('sampleGuide');
    const next = el('sampleNext');
    function step(hint, label, action) {
        el('sampleHint').textContent = hint;
        next.textContent = label;
        next.onclick = action;
        guide.hidden = false;
    }
    function showPump(section) {
        page = 'classes';
        selected = pump.id;
        tab = section;
        render();
        discovery.sync();
    }
    function checkTag() {
        showPump('tags');
        const field = el('verdict')?.querySelector('input');
        if (field) {
            field.value = '2100-P-001';
            field.dispatchEvent(new Event('input'));
            field.focus();
        }
        step('[[t:Try changing P to X in the pump tag. Then compare the two published revisions.]]',
             '[[t:Compare R1 and R2]]', compare);
    }
    function compare() {
        el('bar').querySelector('[data-page="revision"]').click();
        el('revA').value = 'R1';
        el('revB').value = 'R2';
        el('compareRev').click();
        step('[[t:Find the change in design temperature for the pump at FEED. Export R2 to see the complete standard.]]',
             '[[t:Prepare R2 export]]', prepare);
    }
    function prepare() {
        el('bar').querySelector('[data-page="export"]').click();
        el('edition').value = 'R2';
        el('destination').value = 'Synapse';
        el('schemaVersion').value = '1.0.0';
        syncExchangeSchema();
        el('inventory').click();
        step('[[t:Review the inventory, then choose XLSX or CSV in ZIP to download the standard.]]',
             '[[t:Finish tour]]', () => { guide.hidden = true; });
    }
    showPump('properties');
    step('[[t:Compare the pump requirements across FEED, detailed design and handover.]]',
         '[[t:Check pump tag]]', checkTag);
}
el('sampleDismiss').onclick = () => { el('sampleGuide').hidden = true; };
el('sampleProject').onclick = run(async () => {
    if (!confirmLeaveModel()) return;
    const btn = el('sampleProject');
    btn.disabled = true;
    try {
        const sample = availableProjects.find(p => p.sample && !p.retired && p.role === 'editor');
        const res = sample || await api({op:'demo'});
        resetStudio();
        await refresh(res.id,{discard:true});
        if (current?.id === res.id && ['R1','R2'].every(rev =>
            current.events.some(e => e.state === 'published' && e.revision === rev))) {
            startSampleGuide();
        }
    } finally {
        btn.disabled = false;
    }
});
(()=>{
    const dlg=el('palette'), input=el('paletteInput'), list=el('paletteList');
    if(!dlg||!input||!list)return;
    let items=[], activeIndex=0;
    function build(){
        const out=[];
        const isDark=document.documentElement.dataset.theme==='dark';
        const addButton=(button,kind='[[t:Action]]',meta='',focus=false)=>{
            if(!button || button.disabled || button.closest('[hidden]'))return;
            const title=button.textContent.trim().replace(/^＋\s*/, '');
            out.push({kind,title,meta,run:()=>{
                button.click();
                if(focus)(el('sectionPicker').getClientRects().length?el('sectionPicker'):
                    document.querySelector('#navigation [aria-current="page"]'))?.focus();
            }});
        };
        for(const id of ['newProject','sampleProject','viewFile','importDefinitions','pendingAttribute']){
            addButton(el(id));
        }
        for(const button of el('workCommands').querySelectorAll('button[data-command]'))addButton(button);
        if(current){
            addButton(el('validate'),'[[t:Action]]','F8');
            for(const button of el('bar').querySelectorAll('[data-page]'))addButton(button,'[[t:Section]]');
            for(const button of el('navigation').querySelectorAll('[data-page]'))addButton(button,'[[t:Section]]','',true);
        }
        out.push({kind:'[[t:Action]]',title:'[[t:Hide panels]] / [[t:Show panels]]',meta:'Shift+F8',run:()=>{el('panels')?.click();}});
        out.push({kind:'[[t:Action]]',title:'[[t:Toggle theme]]',meta:isDark?'[[t:Light]]':'[[t:Dark]]',run:()=>{globalThis.tectumTheme.apply(isDark?'light':'dark');}});
        out.push({kind:'[[t:Action]]',title:'[[t:Settings]]',meta:'',run:()=>{el('settings')?.click();}});
        if(current?.catalog?.classes){
            for(const c of current.catalog.classes){
                const name=c.change?.name||c.original_name||'';
                out.push({kind:'[[t:Class]]',title:name,meta:c.code+' · '+(roleNames[c.role]||c.role),run:()=>{
                    if(typeof page!=='undefined'){page='classes';selected=c.id;if(typeof render==='function')render();if(typeof discovery!=='undefined')discovery.sync();}
                }});
            }
        }
        if(current?.attributes){
            for(const [id,a] of Object.entries(current.attributes)){
                out.push({kind:'[[t:Attribute]]',title:a.ru||a.en||a.code,meta:a.code,run:()=>{
                    el('attribute').value=id;
                    showAttribute();
                    if(typeof page!=='undefined'){page='attributes';if(typeof render==='function')render();if(typeof discovery!=='undefined')discovery.sync();}
                }});
            }
        }
        return out;
    }
    function renderList(){
        const q=input.value.trim().toLowerCase();
        const all=build();
        items=(q?all.filter(it=>(it.title+' '+it.meta+' '+it.kind).toLowerCase().includes(q)):all).slice(0,30);
        activeIndex=Math.min(activeIndex,Math.max(0,items.length-1));
        if(!items.length){
            input.removeAttribute('aria-activedescendant');
            list.replaceChildren();
            if(el('paletteEmpty'))el('paletteEmpty').hidden=false;
            return;
        }
        if(el('paletteEmpty'))el('paletteEmpty').hidden=true;
        list.replaceChildren(...items.map((it,idx)=>{
            const b=document.createElement('button');
            b.type='button';
            b.className='paletteItem';
            b.id='palette-option-'+idx;
            b.tabIndex=-1;
            b.setAttribute('role','option');
            b.setAttribute('aria-selected','false');
            const left=document.createElement('span');
            left.className='paletteTitle';
            left.textContent=it.title;
            const badge=document.createElement('span');
            badge.className='paletteKind';
            badge.textContent=it.kind;
            const right=document.createElement('span');
            right.className='paletteMeta';
            right.textContent=it.meta;
            b.append(badge,left,right);
            b.onclick=()=>{dlg.close();it.run();};
            return b;
        }));
        markActive();
    }
    function markActive(){
        const active=list.children[activeIndex];
        active.classList.add('active');
        active.setAttribute('aria-selected','true');
        input.setAttribute('aria-activedescendant',active.id);
        if(dlg.open)active.scrollIntoView({block:'nearest'});
    }
    function move(delta){
        if(!items.length)return;
        const previous=list.children[activeIndex];
        previous.classList.remove('active');
        previous.setAttribute('aria-selected','false');
        activeIndex=(activeIndex+delta+items.length)%items.length;
        markActive();
    }
    function open(){
        if(el('workspace').hidden)return;
        if(dlg.open){dlg.close();return;}
        if(document.querySelector('dialog[open]'))return;
        const search=el('regQuery');
        if(!el('personalRegister').hidden && !availableProjects.length) {
            if(search?.getClientRects().length){ search.focus(); search.select(); }
            return;
        }
        input.value='';
        activeIndex=0;
        renderList();
        dlg.showModal();
        input.setAttribute('aria-expanded','true');
        input.focus();
    }
    if(el('openPalette'))el('openPalette').onclick=open;
    input.oninput=()=>{activeIndex=0;renderList();};
    input.onkeydown=e=>{
        if(e.key==='Escape'){e.preventDefault();e.stopPropagation();dlg.close();}
        else if(e.key==='ArrowDown'){e.preventDefault();move(1);}
        else if(e.key==='ArrowUp'){e.preventDefault();move(-1);}
        else if(e.key==='Enter'){e.preventDefault();if(items[activeIndex]){dlg.close();items[activeIndex].run();}}
    };
    dlg.onclose=()=>{
        if(dlg.open)return;
        input.setAttribute('aria-expanded','false');
        input.removeAttribute('aria-activedescendant');
    };
    dlg.onclick=e=>{if(e.target===dlg)dlg.close();};
    document.addEventListener('keydown',e=>{
        if((e.ctrlKey||e.metaKey)&&!e.altKey&&!e.shiftKey&&!e.isComposing&&(e.code==='KeyK'||e.key.toLowerCase()==='k')){
            if(!el('workspace').hidden){e.preventDefault();open();}
        }
    });
})();
el('refresh').onclick = run(() => {
    if (!confirmLeaveModel()) return;
    el('dialog').close();
    return refresh(undefined,{discard:true});
});
el('projects').onchange = run(() => switchModel(el('projects').value));
el('attribute').onchange = showAttribute;
article.oninput = e=>{
    cancel();
    if(e.target.closest('#fields')||e.target.id==='reason'){
        updateSaveState();
    }
};
el('commit').onclick = run(() => save(prepared));
let cancel3D;
function resetExchange() {
    cancel3D?.();
    cancel3D = null;
    el('downloads').hidden = el('direct3D').hidden = true;
    el('send3D').disabled = false;
    el('send3D').onclick = null;
    el('send3DStatus').textContent = '';
    delete el('send3DStatus').dataset.state;
}
el('exchange').onchange = resetExchange;
window.addEventListener('pagehide', () => cancel3D?.());

function offer3D(data, result) {
    if (!globalThis.standardPortable || data.destination !== 'EDWall-3D' ||
        data.schemaVersion !== '1.1.0' || result.blocked || Object.keys(result.tables || {}).length !== 23) return;
    const button = el('send3D'), status = el('send3DStatus');
    const messages = {
        opening:'[[t:Opening 3D…]]',
        preparing:'[[t:Preparing the published XLSX workbook…]]',
        waiting:'[[t:Waiting for 3D to check the workbook…]]',
        received:'[[t:3D confirmed the preview. Review it in 3D before applying.]]',
        rejected:'[[t:3D rejected the workbook. Check the details in 3D.]]',
        invalid:'[[t:Invalid receipt. Check the 3D window before trying again.]]',
        unconfirmed:'[[t:Receipt unconfirmed. Check the 3D window before trying again.]]',
        unavailable:'[[t:Cannot open 3D. Allow pop-ups and check the local suite or adjacent EDWall-3D.html.]]',
        oversize:'[[t:Workbook exceeds 32 MiB. Use the regular export.]]',
        failed:'[[t:Cannot prepare this workbook. Check the inventory and try again.]]',
        changed:'[[t:Selection changed. Check the inventory again.]]',
    };
    const fresh = () => !!current && el('projects').value === data.project &&
        !el('downloads').hidden && button.onclick === start &&
        JSON.stringify(data) === JSON.stringify(selection());
    function report(state, digest) {
        button.disabled = ['opening','preparing','waiting'].includes(state);
        status.dataset.state = state;
        status.textContent = [data.revision, messages[state], digest ? 'SHA-256 ' + digest : ''].filter(Boolean).join(' · ');
    }
    function start() {
        if (button.disabled) return;
        if (!fresh()) return report('changed');
        cancel3D = standardPortable.send3D(window, data, fresh, report);
    }
    button.onclick = start;
    el('direct3D').hidden = false;
    // The bottom panel is fixed on small screens. Keep both actions above it without taking focus.
    const panel = el('narrowPanes');
    if (panel.offsetHeight && button.getBoundingClientRect().bottom > panel.getBoundingClientRect().top - 8) {
        button.scrollIntoView({block:'nearest', inline:'nearest'});
    }
}
function syncExchangeSchema(){
    const schema=el('schemaVersion'), destination=el('destination').value;
    const edwall=destination==='EDWall-3D';
    el('schemaChoice').hidden=edwall;
    el('routeHint').textContent=edwall?'[[t:Complete model · 1.1.0]]':
        (destination==='archive'?'[[t:The archive contains the selected standard, unit definitions and a manifest.]] ':'')+
        '[[t:Use 1.0.0 for exchange. Version 2.0.0 is for isolated tests only.]]';
    for(const option of schema.options)option.disabled=option.hidden=(option.value==='1.1.0')!==edwall;
    if(schema.selectedOptions[0]?.disabled)schema.value=edwall?'1.1.0':'1.0.0';
}
el('destination').onchange=syncExchangeSchema;
function selection() {
    const destination=el('destination').value;
    // The archive wraps the chosen publication without altering its schema.
    const route=destination==='archive'?{destination:'Synapse',bundle:'3.0.0'}:{destination};
    return {project:current.id, revision:el('edition').value, ...route, schemaVersion:el('schemaVersion').value};
}
el('inventory').onclick = run(async () => {
    const data = selection(), snapshot=current;
    resetExchange();
    const result = await api({...data,op:'inventory'});
    if (!current || current!==snapshot || JSON.stringify(data) !== JSON.stringify(selection())) return;
    const error=el('inventoryError');
    error.hidden=!!result.tables;
    error.textContent=error.hidden?'':result.description;
    el('inventoryText').textContent=result.description;
    for(const section of el('exchangeInventory').querySelectorAll('details'))section.open=false;
    el('ruleReport').querySelector('pre').textContent=(result.ruleReport||[]).join('\n');
    const inventory=el('exchangeInventory');
    inventory.hidden=!result.tables;
    const sourceNames=(result.sources||[]).map((value,i)=>i===result.projectSource ?
        snapshot.name+' · '+data.revision : value);
    const sources=sourceNames.map(value=>'<li>'+esc(value)+'</li>').join('');
    const tableNames=entries(result.tables||{}).map(([name,total])=>[result.tableLabels[name],String(total)]);
    if(result.tables) el('inventoryText').textContent=[...result.notes,...sourceNames,
        ...tableNames.map(row=>row.join(' · ')),'','[[t:Rule transfer report]]',...result.ruleReport].join('\n');
    el('inventoryNotes').innerHTML=inventory.hidden?'':result.notes.map(hint).join('');
    el('exchangeContents').innerHTML=inventory.hidden?'':
        (sources?'<h3>[[t:Data sources]]</h3><ul>'+sources+'</ul>':'')+
        tableView(['[[t:Table]]','[[t:Rows]]'],tableNames.map(([name,total])=>[esc(name),total]));
    el('downloads').hidden = false;
    offer3D(data, result);
    el('csv').hidden=el('xlsx').hidden=!!result.blocked||!!data.bundle;
    el('unitDownloads').hidden=!!result.blocked||!data.bundle;
    warn('');
});
for (const format of ['CSV','XLSX']) {
    const exportPublication=run(async () => {
        const data=selection();
        const name=data.bundle?'Standard-'+data.revision+'-'+format+'-'+data.bundle:
            standardFileName(data.destination,data.revision,data.schemaVersion);
        await downloadFile('/api',{...data,op:'export',format},name);
    });
    el(format.toLowerCase()).onclick=el('bundle'+format).onclick=exportPublication;
}
async function downloadFile(path,request,name){
    const res = await send(path,{method:'POST',headers:{
        'X-Soma-Language':document.documentElement.lang, 'Content-Type':'application/json', Authorization:'Bearer ' + token
    },body:JSON.stringify(request)});
    if (!res.ok) throw Error((await readReply(res)).error);
    const link = document.createElement('a');
    link.href = URL.createObjectURL(await readReply(res,true));
    link.download = name + (request.bundle ? '.zip' : request.format === 'CSV' ? (['selectionReport','matrixReport'].includes(request.op)?'.csv':'.zip') : '.xlsx');
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href),30000);
}
// Portable has one private service. It checks disk versions when saving.
if (!globalThis.standardPortable) window.addEventListener('beforeunload',event=>{
    if(!leaving&&(saving||hasPendingEdits())){
        event.preventDefault();
        event.returnValue=true;
    }
});
let polling=false;
if (!globalThis.standardPortable) setInterval(async () => {
    const p = current;
    if (!p||saving||polling||document.hidden) return;
    polling=true;
    try {
        const result = await api({op:'version',project:p.id});
        if(current!==p)return;
        if(!p.reference&&(p.role!==result.role||p.profile!==result.profile||p.versions?.retired!==result.retired||p.lock?.started!==result.lock?.started)){
            if(hasPendingEdits()){conflict();return;}
            el('dialog').close();await refresh(p.id);return;
        }
        if(p.generation!==result.generation)conflict();
    } catch (e) {
        if(current!==p)return;
        if(e.status!==403){warn(e.message);return;}
        ++refreshSerial;
        for(const d of document.querySelectorAll('dialog[open]'))d.close();
        discovery.clear();
        current=null;article.hidden=true;
        el('work').hidden=true;resetStudio();warn(e.message);
        if(e.status===403){
            // Drop all closures, menus and cached records from the revoked session.
            el('workspace').hidden=el('projects').hidden=true;
            try{
                const {ticket}=await api({op:'switchLanguage'});
                sessionStorage.setItem('soma.resume',JSON.stringify({ticket}));
            }finally{location.reload();}
        }
    } finally {polling=false;}
}, 1500);

// Project tools use the same service in the local browser worker and on Server.
const totalLabels={classes:'[[t:Classes]]',attributes:'[[t:Attributes]]',requirements:'[[t:Requirements]]',
    documents:'[[t:Documents]]',rules:'[[t:Masks]]',profiles:'[[t:Profiles]]',definitions:'[[t:Definitions]]'};
const jobKinds={totals:'[[t:Totals]]'};
const jobStates={queued:'[[t:Queued]]',running:'[[t:Running]]',done:'[[t:Done]]',error:'[[t:Error]]'};
const canCollaborate=()=>!!current&&!current.reference;
const canEditCollab=()=>canCollaborate()&&current.role==='editor'&&!current.versions?.retired&&(!current.lock||current.actions.includes('edit'));
function resumePortableView(resume){
    if(resume?.view&&current?.id===resume.project&&resume.generation===current.generation)relationships.resume(resume.view);
}
let jobsPollTimer=null, jobsActive=false;
function syncCollabControls(){
    const writable=canEditCollab();
    el('attachmentAdd').hidden=el('attachmentAdd').disabled=!writable;
    el('attachmentFields').hidden=!writable;
    el('jobStart').hidden=el('jobStart').disabled=!writable;
}
let attachmentProject, attachmentRead=0;
function clearAttachmentPreview(){
    attachmentRead++;
    el('attachmentPreview').hidden=el('attachmentDownload').hidden=true;
    el('attachmentPreview').textContent='';
    el('attachmentDownload').onclick=null;
}
function clearAttachmentInput(){
    el('attachmentName').value=el('attachmentContent').value=el('attachmentFile').value='';
}
async function refreshAttachmentList(){
    if(!canCollaborate())return;
    const project=current;
    const writable=canEditCollab();
    syncCollabControls();
    const r=await api({op:'attachments',project:project.id});
    if(current!==project)return;
    if(attachmentProject!==project.id||!writable)clearAttachmentInput();
    attachmentProject=project.id;
    clearAttachmentPreview();
    const list=el('attachmentList'); list.replaceChildren();
    el('attachmentsEmpty').hidden=!!r.items.length;
    for(const a of r.items){
        const li=document.createElement('li');
        const b=document.createElement('button'); b.type='button'; b.textContent=a.name+' · '+a.size+' B · '+actorLabel(a.author);
        b.onclick=run(async()=>{
            clearAttachmentPreview();
            const read=attachmentRead;
            const got=await api({op:'attachment',project:project.id,id:a.id});
            if(current!==project||read!==attachmentRead||!el('attachmentsDialog').open)return;
            const preview=el('attachmentPreview');
            preview.textContent=got.content;
            preview.hidden=el('attachmentDownload').hidden=false;
            preview.focus();
            el('attachmentDownload').onclick=()=>{
                const link=document.createElement('a');
                link.href=URL.createObjectURL(new Blob([got.content],{type:'text/plain;charset=utf-8'}));
                link.download=(got.name.replace(/\.txt$/i,'').replace(/[^\p{L}\p{N}_ -]/gu,'_')||'attachment')+'.txt';
                link.click();
                setTimeout(()=>URL.revokeObjectURL(link.href),30000);
            };
        });
        li.append(b);
        if(writable){
            const d=document.createElement('button'); d.type='button'; d.textContent='×'; d.setAttribute('aria-label','[[t:Remove]] '+a.name);
            d.onclick=run(async()=>{
                if(current!==project||!canEditCollab()||!confirm('[[t:Remove this attachment from the project?]]'))return;
                await api({op:'detach',project:project.id,id:a.id});
                if(current===project)await refreshAttachmentList();
            });
            li.append(d);
        }
        list.append(li);
    }
    return true;
}
el('totals').onclick=run(async()=>{if(!canCollaborate())return; const r=await api({op:'totals',project:current.id}); el('totalsText').textContent='[[t:Saved model]] · '+r.generation+' · [[t:Excludes pending changes]]\n'+Object.entries(r.counts).map(([k,v])=>(totalLabels[k]||k)+': '+v).join('\n')+'\n\n[[t:Total]]: '+r.total; el('totalsDialog').showModal();});
el('totalsClose').onclick=()=>el('totalsDialog').close();
el('attachments').onclick=run(async()=>{
    if(await refreshAttachmentList())el('attachmentsDialog').showModal();
});
el('attachmentsDialog').addEventListener('close',clearAttachmentPreview);
el('attachmentClose').onclick=()=>el('attachmentsDialog').close();
el('attachmentChoose').onclick=()=>el('attachmentFile').click();
el('attachmentFile').onchange=run(async()=>{
    const file=el('attachmentFile').files[0], project=current;
    el('attachmentFile').value='';
    if(!file||!canEditCollab())return;
    if(file.size>40000)throw Error('[[t:The attachment is too large.]]');
    let text;
    try{
        text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
        if(text.includes('\0'))throw Error();
    }catch{throw Error('[[t:Select a valid UTF-8 text file.]]');}
    if(project!==current||!el('attachmentsDialog').open||!canEditCollab())return;
    if((el('attachmentName').value||el('attachmentContent').value)&&
        !confirm('[[t:Replace the current attachment name and text?]]'))return;
    el('attachmentName').value=file.name;
    el('attachmentContent').value=text;
    el('attachmentContent').focus();
});
el('attachmentAdd').onclick=run(async()=>{
    if(!canEditCollab()||el('attachmentAdd').disabled)return;
    const project=current;
    el('attachmentAdd').disabled=el('attachmentFields').disabled=true;
    try{
        await api({op:'attach',project:project.id,name:el('attachmentName').value,content:el('attachmentContent').value});
        if(project!==current)return;
        clearAttachmentInput();
        await refreshAttachmentList();
    }finally{
        el('attachmentFields').disabled=false;
        syncCollabControls();
    }
});
async function refreshJobs(){
    if(!canCollaborate())return;
    syncCollabControls();
    const project=current;
    const r=await api({op:'jobs',project:project.id});
    if(project!==current)return;
    jobsActive=r.items.some(job=>job.state==='queued'||job.state==='running');
    const list=el('jobList'); list.replaceChildren(); el('jobsEmpty').hidden=!!r.items.length;
    const time=new Intl.DateTimeFormat(document.documentElement.lang,{dateStyle:'short',timeStyle:'medium'});
    for(const j of r.items){
        const li=document.createElement('li');
        const summary=[jobKinds[j.kind]||j.kind,jobStates[j.state]||j.state,actorLabel(j.author)];
        const started=Date.parse(j.created);
        if(Number.isFinite(started))summary.push(time.format(started));
        if(j.result)summary.push('[[t:version]] '+j.result.generation,'[[t:Total]] '+j.result.total);
        if(j.error)summary.push(j.error);
        li.textContent=summary.join(' · ');
        list.append(li);
    }
    return r;
}
function scheduleJobsPoll(){
    clearTimeout(jobsPollTimer);
    if(!el('jobsDialog').open||!canCollaborate()||document.hidden||globalThis.standardPortable)return;
    jobsPollTimer=setTimeout(async()=>{
        try{await refreshJobs();}catch{jobsActive=false;}
        scheduleJobsPoll();
    },jobsActive?500:5000);
}
el('jobs').onclick=run(async()=>{
    if(!canCollaborate()||!await refreshJobs())return;
    el('jobsDialog').showModal();
    scheduleJobsPoll();
});
el('jobsRefresh').onclick=run(async()=>{await refreshJobs(); scheduleJobsPoll();});
el('jobsClose').onclick=()=>el('jobsDialog').close();
el('jobsDialog').addEventListener('close',()=>clearTimeout(jobsPollTimer));
document.addEventListener('visibilitychange',()=>{
    clearTimeout(jobsPollTimer);
    if(!document.hidden&&el('jobsDialog').open)el('jobsRefresh').click();
});
el('jobStart').onclick=run(async()=>{
    if(!canEditCollab()||el('jobStart').disabled)return;
    el('jobStart').disabled=true;
    try{
        await api({op:'jobStart',project:current.id,kind:'totals'});
        await refreshJobs();
        scheduleJobsPoll();
    }finally{syncCollabControls();}
});
