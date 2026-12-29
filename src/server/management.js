'use strict';
let capacity;
const management=(()=>{
    const cmd=(op,text)=>'<button type="button" data-command="'+op+'">'+esc(text)+'</button>';
    const operations={proposalSubmit:'[[t:Proposal received for review]]',tagRelease:'[[t:Tag release]]',retireStandard:'[[t:Retire standard]]',take:'[[t:Check out]]',saveWork:'[[t:Save now]]',accept:'[[t:Check in]]',
        discard:'[[t:Discard changes]]',recover:'[[t:Save and unlock]]',undo:'[[t:Undo last edit]]',redo:'[[t:Redo edit]]',
        edit:'[[t:Attribute change]]',apply:'[[t:Model edit]]',link:'[[t:Shortcut added]]',unlink:'[[t:Shortcut removed]]',move:'[[t:Shortcut moved]]',permission:'[[t:Access]]',placePermission:'[[t:Access to a location]]'};
    const captions={read:'[[t:Read]]',write:'[[t:Write]]',profile:'[[t:Destination settings]]'};
    const decisions={allow:'[[t:Allow]]',deny:'[[t:Deny]]',reset:'[[t:Remove rule]]'};
    const placeRights={browse:'[[t:See location]]',organise:'[[t:Organise location]]'};
    // Keep stored routing keys intact and resolve only locations visible in the current catalogue.
    function historyNote(event,tree){
        const note=event.reason||'';
        const folderName=id=>tree.folders[id]?.title||tree.system[id]||'[[t:Folder unavailable]]';
        if(['link','move','unlink'].includes(event.state))return folderName(note);
        const place=event.state==='placePermission';
        if(!place&&event.state!=='permission')return note;
        const fields=note.split(' ');
        const location=place?folderName(fields.shift()):'';
        const [subject,right,decision]=fields;
        const rights=place?placeRights:captions;
        if(fields.length!==3||!subject||!Object.hasOwn(rights,right)||!Object.hasOwn(decisions,decision))return '';
        const recipient=subject==='Everyone'?'[[t:Everyone]]':subject.startsWith('@')?'[[t:Group]]':actorLabel(subject);
        return [location,recipient,rights[right],decisions[decision]].filter(Boolean).join(' · ');
    }
    function work(p){
        const l=p.lock, mine=l?.owner===el('identity').textContent;
        const next=!l&&p.actions.find(op=>['review','approved','published'].includes(op));
        el('work').hidden=p.reference||!p.take&&!l&&!next;
        el('workCommands').innerHTML=l?'<strong>'+esc('[[t:Checked out]] · '+actorLabel(l.owner))+'</strong>'+
            (mine&&p.take?'<small>[[t:Last saved change set]] · '+esc(l.saved.slice(11,19))+' UTC</small>'+
            cmd('saveWork',operations.saveWork)+
            (l.base===l.generation?'':cmd('accept',operations.accept))+
            '<button id="workMore" type="button" aria-controls="workSecondary" aria-expanded="false">[[t:More actions]]</button>'+
            '<div id="workSecondary" class="line">'+
            (l.undo?cmd('undo',operations.undo):'')+(l.redo?cmd('redo',operations.redo):'')+
            cmd('discard',l.base===l.generation?'[[t:Unlock]]':operations.discard)+'</div>':
            capacity==='Administrator'?cmd('recover',operations.recover):''):
            (p.take?cmd('take',operations.take):'')+(next?cmd('workflow',labels[next]):'');
    }
    async function execute(op){
        if(saving||!canLeaveForm())return;
        const p=current;
        let reason='';
        if(op==='recover'){
            reason=prompt('[[t:Change set name]]')?.trim();
            if(!reason)return;
        }
        if(op==='discard'&&p.lock.generation!==p.lock.base&&!confirm('[[t:Discard the entire change set]]?'))return;
        // Prevent edits from starting while a checkout is being accepted or released.
        const host=el('workspace');
        host.inert=true;
        try{
            await api({op,project:p.id,generation:p.lock?.generation??p.generation,reason});
            await refresh(p.id);
        }finally{
            host.inert=false;
        }
    }
    el('workCommands').onclick=e=>{
        if(e.target.id==='workMore'){
            const expanded=e.target.getAttribute('aria-expanded')==='true';
            e.target.setAttribute('aria-expanded',String(!expanded));
            return;
        }
        const op=e.target.dataset.command;
        if(op==='workflow'){
            document.querySelector('#bar [data-page="revision"]').click();
            if(article.classList.contains('hidePanels'))el('panels').click();
            discovery.revealPane('properties',e.target);
            el('reason').focus();
        }else if(op)run(()=>execute(op))();
    };
    async function catalogue(host){
        const p=current, tree=await api({op:'catalogue'});
        if(p!==current||host.hidden)return;
        const edit=canCreate&&!p.reference;
        const projects=new Map(availableProjects.map(v=>[v.id,v.name+' · '+v.revision]));
        const places={};
        for(const k of tree.writable){
            if(k)places[k]=tree.folders[k]?.title||tree.system[k];
        }
        function folder(k,title,child=false){
            const ids=k==='frequent'?tree.frequent:tree.links.filter(([id])=>id===k).map(([,v])=>v);
            const locked=tree.locked[k]||0;
            const rows=ids.map(id=>{
                const move=edit&&tree.movable.some(([f,v])=>f===k&&v===id);
                return '<div class="shortcut" draggable="'+(move||edit&&['loose','frequent'].includes(k))+'" data-project="'+esc(id)+'">'+
                    '<button class="'+(p.id===id?'chosen':'')+'" data-do="project" data-id="'+esc(id)+'">'+esc(projects.get(id))+'</button>'+
                    (move?cmd('destination','[[t:Move shortcut]]')+cmd('unlink','×'):'')+'</div>';
            }).join('');
            return '<details open data-folder="'+esc(k)+'"><summary>'+esc(title)+' · '+(ids.length+locked)+'</summary>'+rows+
                (locked?'<p>[[t:Restricted shortcut]] · '+locked+'</p>':'')+
                entries(tree.folders).filter(([,f])=>f.parent===k).map(([id,f])=>folder(id,f.title,true)).join('')+
                (edit&&places[k]?'<div class="line">'+cmd('link','＋ [[t:Shortcut]]')+(!child?cmd('folder','＋ [[t:Folder]]'):'')+
                    (tree.folders[k]?cmd('renameFolder','[[t:Rename folder]]')+cmd('removeFolder','[[t:Delete folder]]'):'')+'</div>':'')+'</details>';
        }
        host.insertAdjacentHTML('beforeend',(p.reference?'<p>CFIHOS Extended · [[t:reference]]</p>':'')+
            entries(tree.system).map(([k,t])=>folder(k,t)).join('')+
            entries(tree.folders).filter(([,f])=>!f.parent).map(([k,f])=>folder(k,f.title)).join('')+
            (edit?cmd('folder','＋ [[t:Root folder]]'):'')+
            '<h2>[[t:Change log]]</h2><div data-log></div>');
        function logs(page){
            const log=host.querySelector('[data-log]');
            log.querySelector('[data-more]')?.remove();
            log.insertAdjacentHTML('beforeend',page.history.map(e=>'<p>'+
                esc([e.revision,states[e.state]||operations[e.state]||'[[t:Change log]]',actorLabel(e.author)].filter(Boolean).join(' · '))+
                '<small>'+esc(utc(e.time))+'</small>'+esc(historyNote(e,tree))+'</p>').join(''));
            if(page.cursor){
                const more=document.createElement('button');
                more.dataset.more='';
                more.textContent='[[t:Older changes]]';
                more.onclick=run(async()=>{
                    more.disabled=true;
                    try{
                        const next=await api({op:'historyPage',project:p.id,generation:p.generation,...page.cursor});
                        if(current===p&&more.isConnected)logs(next);
                    }finally{more.disabled=false;}
                });
                log.append(more);
            }
        }
        if(p.versions)logs(p.versions);
        const update=async data=>{
            await api(data);
            if(current===p){const top=host.scrollTop;host.querySelectorAll(':scope > :nth-child(n+3)').forEach(n=>n.remove());
                await catalogue(host);host.scrollTop=top;}
        };
        host.onclick=e=>{
            const op=e.target.dataset.command;
            if(!op)return;
            const folder=e.target.closest('[data-folder]')?.dataset.folder||'';
            const project=e.target.closest('[data-project]')?.dataset.project||p.id;
            if(op==='destination'){
                const item=e.target.closest('[data-project]');
                if(item.querySelector('select'))return;
                const destinations=Object.fromEntries(entries(places).filter(([id])=>id!==folder));
                item.insertAdjacentHTML('beforeend',select('target','[[t:Move shortcut]]',{'':'—',...destinations}));
                const picker=item.querySelector('select');
                picker.focus();
                picker.onchange=()=>{if(picker.value)run(()=>update({op:'move',project,source:folder,folder:picker.value}))();};
                return;
            }
            const naming=op==='folder'||op==='renameFolder';
            const title=naming?prompt('[[t:Folder name]]',op==='renameFolder'?places[folder]:'')?.trim():'';
            if(naming&&!title)return;
            if(op==='removeFolder'&&!confirm('[[t:Delete empty folder]]?'))return;
            run(()=>update({op,project,folder,title}))();
        };
        let drag;
        host.ondragstart=e=>{
            const item=e.target.closest('[data-project]');
            if(item?.draggable)drag={project:item.dataset.project,source:item.closest('details').dataset.folder};
        };
        host.ondragend=()=>{drag=null;};
        host.ondragover=e=>{if(drag&&places[e.target.closest('details')?.dataset.folder])e.preventDefault();};
        host.ondrop=e=>{
            e.preventDefault();
            const folder=e.target.closest('details')?.dataset.folder;
            if(drag&&places[folder])run(()=>update({op:places[drag.source]?'move':'link',...drag,folder}))();
            drag=null;
        };
    }
    async function rights(message=''){
        const d=el('accessDialog'), a=await api({op:'access'});
        const users=Object.fromEntries(a.users.map(v=>[v,v]));
        const subjects={Everyone:'[[t:Everyone]]',...users,...Object.fromEntries(entries(a.teams).map(([id,t])=>['@'+id,'[[t:Group]] · '+t]))};
        const places=Object.fromEntries(entries(a.places).map(([id,f])=>[id,
            (f.parent?a.places[f.parent].title+' / ':'')+f.title]));
        d.innerHTML='<div class="line"><h2 id="accessTitle">[[t:Access control]]</h2>'+cmd('close','[[t:Close]]')+'</div>'+
            '<form><fieldset class="accessGroup"><legend>[[t:Groups]]</legend>'+pair(input('title','[[t:New group]]'),cmd('team','[[t:Create group]]'))+
            pair(select('team','[[t:Group]]',a.teams),select('name','[[t:User]]',users))+
            '<div class="line">'+cmd('join','[[t:Add member]]')+cmd('leave','[[t:Exclude]]')+cmd('removeTeam','[[t:Delete group]]')+'</div>'+
            entries(a.teams).map(([id,title])=>hint(title+' · '+a.members.filter(([k])=>id===k).map(([,n])=>n).join(', '))).join('')+
            '</fieldset><fieldset class="accessGroup"><legend>[[t:Standards]]</legend>'+select('folder','[[t:Shared folder]]',places)+
            cmd('descendants','[[t:Select current standards in this branch]]')+entries(a.projects).map(([key,title])=>'<label><input type="checkbox" name="project" value="'+esc(key)+'" '+(current?.id===key?'checked':'')+'>'+esc(title)+'</label>').join('')+
            select('subject','[[t:User or group]]',{'':'[[t:Choose a recipient]]',...subjects},'',true)+pair(select('right','[[t:Permission]]',captions),select('decision','[[t:Action]]',decisions))+
            cmd('permission','[[t:Apply to selected]]')+
            '</fieldset><fieldset class="accessGroup"><legend>[[t:Folder and shortcut permissions]]</legend>'+
            hint('[[t:Allow limits visibility or organisation to selected recipients. Deny takes priority. Standard access is separate.]]')+
            pair(select('shortcut','[[t:Location]]',{}),select('placeRight','[[t:Permission]]',placeRights))+
            cmd('placePermission','[[t:Apply to location]]')+'</fieldset><output role="status">'+esc(message)+'</output></form>'+
            tableView(['[[t:Location]]','[[t:Recipient]]','[[t:Permission]]','[[t:Decision]]','[[t:Author]] · UTC'],
                a.placeRights.map(([f,k,s,r,v,u,t])=>[places[f]+(k?' / '+a.projects[k]:''),subjects[s],
                    placeRights[r],decisions[v],u+' · '+t.slice(0,16)].map(esc)))+
            tableView(['[[t:Standard]]','[[t:Recipient]]','[[t:Permission]]','[[t:Decision]]','[[t:Author]] · UTC'],a.rights.map(([k,s,r,v,u,t])=>
                [a.projects[k],subjects[s],captions[r],decisions[v],u+' · '+t.slice(0,16)].map(esc)));
        if(!d.open)d.showModal();
        const controls=d.querySelector('form').elements;
        const setLocation=()=>{
            const key=controls.folder.value;
            controls.shortcut.innerHTML=options({'':places[key],...Object.fromEntries(
                a.links.filter(([f])=>f===key).map(([,k])=>[k,places[key]+' / '+a.projects[k]]))},'');
        };
        controls.folder.onchange=setLocation;
        setLocation();
        d.querySelector('form').onsubmit=e=>e.preventDefault();
        d.onclick=async e=>{
            const op=e.target.dataset.command;
            if(!op)return;
            if(op==='close'){d.close();return run(()=>refresh())();}
            if(op==='removeTeam'&&!confirm('[[t:Delete this group and its access rules]]?'))return;
            const form=new FormData(d.querySelector('form'));
            if(op==='descendants'){
                const root=form.get('folder');
                const ids=new Set(a.links.filter(([f])=>f===root||a.places[f].parent===root).map(([,k])=>k));
                for(const box of d.querySelectorAll('input[name=project]'))box.checked=ids.has(box.value);
                return;
            }
            if(op==='permission'&&(!form.get('subject')||!form.get('project'))){
                d.querySelector('output').textContent='[[t:Select a recipient and at least one standard]].';return;
            }
            try{
                await api({...Object.fromEntries(form),op,projects:form.getAll('project').join(',')});
                await rights('[[t:Access updated]]');
            }catch(err){d.querySelector('output').textContent=err.message;}
        };
    }
    el('manageAccess').onclick=run(rights);
    const utc = time => time.slice(0,19).replace('T',' ')+' UTC';
    function versions(p) {
        const host=el('versions'), v=p.versions;
        host.replaceChildren();
        if (!v) return;
        const row=(name,value)=>'<div><dt>'+name+'</dt><dd>'+esc(value||'—')+'</dd></div>';
        host.innerHTML='<dl class="passport">'+row('ID',p.id)+row('[[t:Name]]',p.name)+
            row('[[t:Version]]',v.version)+row('UTC',utc(v.modified))+
            row('[[t:Checked out]]',actorLabel(p.lock?.owner))+row('[[t:Status]]',v.retired?'[[t:Retired]]':p.state)+
            row('[[t:Description]]',p.description)+row('[[t:Profiles]]',Object.keys(p.model.profiles||{}).join(', '))+'</dl>'+
            (v.canTag?'<form id="tagRelease" class="line">'+['[[t:Major]]','[[t:Minor]]','[[t:Revision]]'].map((title,i)=>
                '<label>'+title+'<input required type="number" min="0" max="999999999" name="part" value="'+
                (i===0?Number(v.version.split('.')[0])+1:0)+'"></label>').join('')+
                '<button class="primary">[[t:Tag release]]</button></form>':'')+
            (v.canRetire?cmd('retireStandard','[[t:Retire standard]]'):'')+
            (v.tags.length?tableView(['[[t:Version]]','[[t:Publication]]','[[t:Author]]','UTC','[[t:Checksum]]'],
                v.tags.map(t=>[t.version,t.revision,actorLabel(t.author),utc(t.time),t.checksum].map(esc))):'')+
            (v.archives.length?'<h2>[[t:Saved change sets]]</h2>'+v.archives.map(a=>
                '<p><button data-archive="'+esc(a.id)+'">'+esc(a.label)+'</button> '+esc(actorLabel(a.owner)+' · '+utc(a.time))+'</p>').join('')+
                '<div id="archiveDetails"></div>':'');
        const request=data=>api({project:p.id,generation:p.generation,...data});
        if(p.role!=="reviewer"){
            if(registerRows('schema').length)host.insertAdjacentHTML('beforeend',
                heading('[[t:Configurations]]')+configurationManager());
            composition(host,p,request);
            compareFiles(host,p);
        }
        if(v.canTag)el('tagRelease').onsubmit=run(async ()=>{
            const version=new FormData(el('tagRelease')).getAll('part').join('.');
            await request({op:'tagRelease',version});
            await refresh(p.id);
        });
        host.onclick=e=>{
            if(!e.target.matches("[data-command],[data-archive]"))return;
            run(async ()=>{
                if(e.target.dataset.command==='retireStandard'){
                    const reason=prompt('[[t:Reason for retirement]]')?.trim();
                    if(!reason)return;
                    await request({op:'retireStandard',reason});
                    await refresh(p.id);
                    return;
                }
                const cell=value=>value===null?'—':esc(typeof value==='string'?value:JSON.stringify(value));
                const archive=e.target.dataset.archive;
                if(!archive)return;
                const out=el('archiveDetails');
                out.dataset.id=archive;
                out.textContent='[[t:Loading]]…';
                const data=await request({op:'archive',archive});
                if(p!==current||out.dataset.id!==archive)return;
                out.innerHTML='<h3>'+esc(data.name+' · '+data.code)+'</h3>'+hint(data.description)+
                    tableView(['[[t:Section and item]]','[[t:Field]]','[[t:Saved change set]]','[[t:Current]]'],
                        data.rows.flatMap(r=>r.fields.map(f=>[esc(r.title),esc(f.path.map(k=>Object.hasOwn(fieldTitles,k)?fieldTitles[k]:k).join(' / ')),
                            cell(f.before),cell(f.after)])),
                        '[[t:No model differences]]');
                out.append(details('[[t:View snapshot]]',data.snapshot));
            })();
        };
    }
    function compareFiles(host,p){
        const panel=document.createElement("details");
        host.append(panel);
        const choices={file:'[[t:Second package]]','':'[[t:Current]]'};
        for(const e of p.events)if(e.state==='published')choices[e.revision]=e.revision;
        const input=packageInput;
        panel.innerHTML='<summary>[[t:Compare packages]] · Excel / CSV</summary>'+
            packageInstructions()+
            '<div class="line">'+input('fileA','[[t:First package]]')+pick('otherSource','[[t:Compare to]]',choices,'file')+
            input('fileB','[[t:Second package]]')+'<button id="comparePackages">[[t:Compare]]</button></div><div id="fileDelta"></div>';
        const out=el('fileDelta'), a=bindPackageInput('fileA'), b=bindPackageInput('fileB'), select=el('otherSource');
        let sequence=0;
        a.onchange=b.onchange=select.onchange=()=>{
            el('fileBPicker').hidden=select.value!=='file';sequence++;out.replaceChildren();
        };
        const encode=async files=>JSON.stringify(await Promise.all([...files].map(file=>new Promise((resolve,reject)=>{
            const reader=new FileReader();
            reader.onload=()=>resolve({name:file.name,data:reader.result.split(',')[1]});
            reader.onerror=()=>reject(Error('[[t:Cannot read file]].'));
            reader.readAsDataURL(file);
        }))));
        el('comparePackages').onclick=run(async()=>{
            const step=++sequence, against=select.value;
            const second=against==='file'?b.files:[];
            out.textContent='[[t:Loading]]…';
            try{
                if([...a.files,...second].reduce((n,f)=>n+f.size,0)>47*1024**2)
                    throw Error('[[t:Select a package up to]] 47 [[t:MiB]].');
                const result=await api({op:'compareFiles',project:p.id,generation:p.generation,
                    files:await encode(a.files),against,other:await encode(second)},'/files');
                if(sequence!==step||p!==current)return;
                const flags={added:'[[t:Added]]',removed:'[[t:Deleted]]',changed:'[[t:Modified]]',
                    rename:'[[t:Renamed]]',role:'[[t:Role changed]]',homonym:'[[t:Same name, different IDs]]'};
                out.innerHTML=hint(result.sources.map(s=>s.label+' · '+s.revision+' · '+s.profile).join(' → '))+
                    pick('fileFlag','[[t:Changes]]',{'':'[[t:All changes]]',...flags})+
                    '<input id="fileSearch" type="search" aria-label="[[t:Search changes]]" placeholder="[[t:Code, field or value]]"><div id="fileChanges"></div>';
                function show(limit=100){
                    const flag=el('fileFlag').value,query=el('fileSearch').value.toLowerCase();
                    const filtered=result.rows.filter(r=>(!flag||r.flags.includes(flag))&&JSON.stringify(r).toLowerCase().includes(query));
                    const cell=v=>esc(typeof v==='string'?v:JSON.stringify(v));
                    el('fileChanges').innerHTML=hint('[[t:Records]] · '+filtered.length)+tableView(
                        ['[[t:Changes]]','[[t:Section and item]]','[[t:Field]]','A','B'],
                        filtered.slice(0,limit).flatMap(r=>r.fields.map(f=>[esc(r.flags.map(k=>flags[k]).join(' · ')),
                            esc(r.label??r.title),esc(f.label??f.path.join(' / ')),
                            cell(f.beforeLabel??f.before),cell(f.afterLabel??f.after)])),
                        '[[t:No matching changes]]')+(filtered.length>limit?'<button id="moreFiles">[[t:Show more]]</button>':'');
                    if(el('moreFiles'))el('moreFiles').onclick=()=>show(limit+100);
                }
                el('fileSearch').oninput=el('fileFlag').onchange=()=>show();
                show();
            }catch(error){if(sequence===step)out.textContent=error.message;}
        });
    }
    function composition(host,p,request){
        const panel=document.createElement("details");
        const saved=p.model.definitions?.composition;
        panel.innerHTML='<summary>[[t:Composition]] · '+(saved?.pins.length||0)+'</summary><section></section>';
        host.append(panel);
        let pins=(saved?.pins||[]).map(r=>({...r})), abstract=!!p.model.definitions?.abstract;
        const box=panel.querySelector('section');
        const edit=p.take&&p.lock?.owner===el('identity').textContent;
        let items,choices={},sequence=0;
        panel.ontoggle=run(async()=>{
            if(!panel.open||items)return;
            const response=await request({op:'composition'});
            if(p!==current)return;
            items=new Map(response.items.map(r=>[r.id,r]));
            draw();
        });
        function draw(){
            sequence++;
            panel.querySelector('summary').textContent='[[t:Composition]] · '+pins.length;
            choices={};
            const available=Object.fromEntries([...items].filter(([id])=>!pins.some(r=>r.id===id))
                .map(([id,r])=>[id,r.name+' · '+id]));
            box.innerHTML=hint('[[t:Lower rows have higher priority. Project changes are compared separately.]]')+
                '<div class="line"><label><input id="abstractPart" type="checkbox" '+(abstract?'checked ':'')+
                (edit?'':'disabled')+'> [[t:Abstract fragment]]</label>'+
                (count(available)?pick('basePick','[[t:Standard]]',available)+'<button id="addBase">＋ [[t:Add]]</button>':'')+'</div>'+
                tableView(['[[t:Priority]]','[[t:Name]] · ID','[[t:Required version]]','[[t:Actual version]]',''],pins.map((r,i)=>{
                    const part=items.get(r.id);
                    return [String(i+1),esc(part?.name||r.name)+'<br>'+code(r.id)+(r.abstract?' · [[t:Abstract fragment]]':''),
                        part?pick('required'+i,'[[t:Required version]]',Object.fromEntries(entries(part.revisions)
                            .map(([k,v])=>[k,k+' · '+v])),r.revision):esc(r.revision+' · '+r.required),
                        esc(part?.actual||'[[t:Unavailable]]'),'<div class="line">'+
                        (i?'<button data-shift="-1" data-index="'+i+'">↑</button>':'')+
                        (i<pins.length-1?'<button data-shift="1" data-index="'+i+'">↓</button>':'')+
                        '<button data-shift="0" data-index="'+i+'">[[t:Remove]]</button></div>'];
                }))+'<button id="planBases">[[t:Preview composition]]</button><div id="baseResult"></div>';
            el('abstractPart').onchange=e=>{abstract=e.target.checked;draw();};
            if(el('addBase'))el('addBase').onclick=()=>{
                const id=el('basePick').value;
                pins.push({id,revision:Object.keys(items.get(id).revisions)[0]});
                draw();
            };
            pins.forEach((r,i)=>{
                const select=el('required'+i);
                if(select)select.onchange=()=>{r.revision=select.value;draw();};
            });
            box.querySelectorAll('[data-shift]').forEach(b=>b.onclick=()=>{
                const i=Number(b.dataset.index), shift=Number(b.dataset.shift);
                const [item]=pins.splice(i,1);
                if(shift)pins.splice(i+shift,0,item);
                draw();
            });
            el('planBases').onclick=run(preview);
        }
        async function preview(){
            const step=++sequence, out=el('baseResult');
            out.textContent='[[t:Loading]]…';
            const input={started:p.lock?.started||'',abstract:abstract?'yes':'no',
                pins:JSON.stringify(pins.map(({id,revision})=>({id,revision}))), choices:JSON.stringify(choices)};
            let report;
            try{report=await request({...input,op:'composePreview'});}
            catch(error){out.textContent=error.message;return;}
            if(step!==sequence||current!==p)return;
            const cell=value=>{
                if(value==null)return '—';
                if(typeof value!=='object')return esc(value);
                const name=value.original_name||value.ru||value.name||value.state||value.reason;
                return '<details><summary>'+esc(name||'[[t:Value]]')+'</summary>'+
                    entries(value).filter(([,v])=>v!=null&&v!=='').map(([k,v])=>
                        '<div><strong>'+esc(fieldTitles[k]||k)+'</strong> '+cell(v)+'</div>').join('')+'</details>';
            };
            const actions={'':'[[t:Choose]]',base:'[[t:New base]]',project:'[[t:Project]]'};
            const rows=report.rows.map((r,i)=>({...r,i})).sort((a,b)=>Number(b.conflict)-Number(a.conflict));
            out.innerHTML=hint('[[t:Unresolved conflicts]] · '+report.unresolved)+
                tableView(['[[t:Field]]','[[t:Previous base]]','[[t:New base]]','[[t:Project]]','[[t:Result]]','[[t:Origin]]'],
                rows.map(r=>[esc(r.path.map(k=>report.titles[k]||groupNames[k]||fieldTitles[k]||k).join(' / ')),
                    cell(r.old),cell(r.incoming),cell(r.local),r.conflict?pick('choice'+r.i,'[[t:Choose]]',actions,r.choice):cell(r.result),
                    r.conflict&&!r.choice?'—':esc(report.names[r.source]||'[[t:Project]]')]))+
                '<div class="line"><button id="saveDiff">[[t:Save differences]] · CSV</button>'+
                (edit&&!report.unresolved?'<button id="saveBases" class="primary">[[t:Apply]]</button>':'')+
                (canCreate&&!report.unresolved?'<button id="copyBases">[[t:Save copy]]</button>':'')+'</div>';
            out.prepend(out.lastElementChild);
            for(const r of rows)if(r.conflict)el('choice'+r.i).onchange=run(async()=>{
                choices[r.i]=el('choice'+r.i).value;
                await preview();
            });
            const save=op=>run(async()=>{
                if(!canLeaveForm())return;
                const name=op==='composeCopy'?prompt('[[t:New project name]]')?.trim():'';
                if(op==='composeCopy'&&!name)return;
                const reason=prompt('[[t:Reason]]')?.trim();
                if(!reason)return;
                const result=await request({...input,op,name,reason,fingerprint:report.fingerprint});
                await refresh(result.id);
            });
            if(el('saveBases'))el('saveBases').onclick=save('composeSave');
            if(el('copyBases'))el('copyBases').onclick=save('composeCopy');
            el('saveDiff').disabled=!!report.unresolved;
            el('saveDiff').onclick=()=>{
                const csv=[['project','generation','path','previous','incoming','local','result','source','decision','pins'],
                    ...rows.map(r=>[p.id,p.generation,r.path,r.old,r.incoming,r.local,r.result,r.source,r.choice,report.pins])]
                    .map((row,i)=>row.map((v,j)=>{
                        // Keep column names and fixed identifiers literal. Typed values use JSON.
                        const raw=i&&((j>=2&&j<=6)||j===9)?JSON.stringify(v):String(v);
                        const text=/^\s*[=+\-@]|^[\t\r\n]/.test(raw)?"'"+raw:raw;
                        return '"'+text.replaceAll('"','""')+'"';
                    }).join(',')).join('\r\n');
                const a=document.createElement('a');
                a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
                a.download='EDWall-differences.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
            };
        }
    }
    return {work,catalogue,versions};
})();
