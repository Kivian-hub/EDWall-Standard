'use strict';
let capacity;
const management=(()=>{
    const cmd=(op,text)=>'<button type="button" data-command="'+op+'">'+esc(text)+'</button>';
    const operations={tagRelease:'[[t:Tag release]]',retireStandard:'[[t:Retire standard]]',take:'[[t:Check out]]',saveWork:'[[t:Save now]]',accept:'[[t:Check in]]',
        discard:'[[t:Discard changes]]',recover:'[[t:Save and unlock]]',undo:'[[t:Undo last edit]]',
        edit:'[[t:Attribute change]]',apply:'[[t:Model edit]]',link:'[[t:Shortcut added]]',unlink:'[[t:Shortcut removed]]',move:'[[t:Shortcut moved]]',permission:'[[t:Access]]'};
    function work(p){
        const l=p.lock, mine=l?.owner===el('identity').textContent;
        const host=el('work');
        host.hidden=p.reference||!p.take&&!l;
        host.innerHTML=l?'<strong>'+esc('[[t:Checked out]] · '+l.owner)+'</strong>'+
            (mine&&p.take?'<small>[[t:Autosave]] · '+esc(l.saved.slice(11,19))+' UTC</small>'+
            cmd('saveWork',operations.saveWork)+(l.undo?cmd('undo',operations.undo):'')+
            (l.base===l.generation?cmd('discard','[[t:Unlock]]'):cmd('accept',operations.accept)+cmd('discard',operations.discard)):
            capacity==='Administrator'?cmd('recover',operations.recover):''):p.take?cmd('take',operations.take):'';
    }
    async function execute(op){
        const p=current;
        let reason='';
        if(op==='recover'){
            reason=prompt('[[t:Change set name]]')?.trim();
            if(!reason)return;
        }
        if(op==='discard'&&p.lock.generation!==p.lock.base&&!confirm('[[t:Discard the entire change set]]?'))return;
        await api({op,project:p.id,generation:p.lock?.generation??p.generation,reason});
        await refresh(p.id);
    }
    el('work').onclick=e=>{const op=e.target.dataset.command;if(op)run(()=>execute(op))();};
    async function catalogue(host){
        const p=current, tree=await api({op:'catalogue'});
        if(p!==current||host.hidden)return;
        const edit=canCreate&&!p.reference;
        const projects=new Map(availableProjects.map(v=>[v.id,v.name+' · '+v.revision]));
        const places={personal:tree.system.personal,public:tree.system.public};
        for(const [k,f] of entries(tree.folders))places[k]=f.title;
        function folder(k,title,child=false){
            const ids=k==='frequent'?tree.frequent:tree.links.filter(([id])=>id===k).map(([,v])=>v);
            const rows=ids.map(id=>'<div class="shortcut" draggable="'+edit+'" data-project="'+esc(id)+'">'+
                '<button class="'+(p.id===id?'chosen':'')+'" data-do="project" data-id="'+esc(id)+'">'+esc(projects.get(id))+'</button>'+
                (edit&&places[k]?cmd('unlink','×'):'')+'</div>').join('');
            return '<details open data-folder="'+esc(k)+'"><summary>'+esc(title)+' · '+ids.length+'</summary>'+rows+
                entries(tree.folders).filter(([,f])=>f.parent===k).map(([id,f])=>folder(id,f.title,true)).join('')+
                (edit&&places[k]?'<div class="line">'+cmd('link','＋ [[t:Shortcut]]')+(!child?cmd('folder','＋ [[t:Folder]]'):'')+
                    (tree.folders[k]?cmd('removeFolder','[[t:Delete folder]]'):'')+'</div>':'')+'</details>';
        }
        host.insertAdjacentHTML('beforeend',(p.reference?'<p>CFIHOS Extended · [[t:reference]]</p>':'')+
            entries(tree.system).map(([k,t])=>folder(k,t)).join('')+
            entries(tree.folders).filter(([,f])=>!f.parent).map(([k,f])=>folder(k,f.title)).join('')+
            (edit?cmd('folder','＋ [[t:Root folder]]'):'')+
            '<h2>[[t:Change log]]</h2>'+(p.versions?.history||[]).map(e=>'<p>'+
                esc([e.revision,states[e.state]||operations[e.state]||e.state,e.author].filter(Boolean).join(' · '))+
                '<small>'+esc(utc(e.time))+'</small>'+esc(e.reason)+'</p>').join(''));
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
            const title=op==='folder'?prompt('[[t:Folder name]]')?.trim():'';
            if(op==='folder'&&!title)return;
            if(op==='removeFolder'&&!confirm('[[t:Delete empty folder]]?'))return;
            run(()=>update({op,project,folder,title}))();
        };
        let drag;
        host.ondragstart=e=>{
            const item=e.target.closest('[data-project]');
            if(item)drag={project:item.dataset.project,source:item.closest('details').dataset.folder};
        };
        host.ondragover=e=>{if(drag&&places[e.target.closest('details')?.dataset.folder])e.preventDefault();};
        host.ondrop=e=>{
            e.preventDefault();
            const folder=e.target.closest('details')?.dataset.folder;
            if(drag&&places[folder])run(()=>update({op:places[drag.source]?'move':'link',...drag,folder}))();
            drag=null;
        };
    }
    async function rights(){
        const d=el('accessDialog'), a=await api({op:'access'});
        const users=Object.fromEntries(a.users.map(v=>[v,v]));
        const subjects={Everyone:'Everyone',...users,...Object.fromEntries(entries(a.teams).map(([id,t])=>['@'+id,'[[t:Group]] · '+t]))};
        const captions={read:'[[t:Read]]',write:'[[t:Write]]',profile:'[[t:Destination settings]]'};
        const decisions={allow:'[[t:Allow]]',deny:'[[t:Deny]]',reset:'[[t:Remove rule]]'};
        d.innerHTML='<div class="line"><h2>[[t:Access control]]</h2>'+cmd('close','[[t:Close]]')+'</div>'+
            '<form>'+pair(input('title','[[t:New group]]'),cmd('team','[[t:Create group]]'))+
            pair(select('team','[[t:Group]]',a.teams),select('name','[[t:User]]',users))+
            '<div class="line">'+cmd('join','[[t:Add member]]')+cmd('leave','[[t:Exclude]]')+cmd('removeTeam','[[t:Delete group]]')+'</div>'+
            entries(a.teams).map(([id,title])=>hint(title+' · '+a.members.filter(([k])=>id===k).map(([,n])=>n).join(', '))).join('')+
            '<h3>[[t:Standards]]</h3>'+entries(a.projects).map(([key,title])=>'<label><input type="checkbox" name="project" value="'+esc(key)+'" '+(current?.id===key?'checked':'')+'>'+esc(title)+'</label>').join('')+
            select('subject','[[t:User or group]]',{'':'[[t:Choose a recipient]]',...subjects},'',true)+pair(select('right','[[t:Permission]]',captions),select('decision','[[t:Action]]',decisions))+
            cmd('permission','[[t:Apply to selected]]')+'<output></output></form>'+
            tableView(['[[t:Standard]]','[[t:Recipient]]','[[t:Permission]]','[[t:Decision]]','[[t:Author]] · UTC'],a.rights.map(([k,s,r,v,u,t])=>
                [a.projects[k],subjects[s],captions[r],decisions[v],u+' · '+t.slice(0,16)].map(esc)));
        if(!d.open)d.showModal();
        d.querySelector('form').onsubmit=e=>e.preventDefault();
        d.onclick=async e=>{
            const op=e.target.dataset.command;
            if(!op)return;
            if(op==='close'){d.close();return run(()=>refresh())();}
            if(op==='removeTeam'&&!confirm('[[t:Delete this group and its access rules]]?'))return;
            const form=new FormData(d.querySelector('form'));
            if(op==='permission'&&(!form.get('subject')||!form.get('project'))){
                d.querySelector('output').textContent='[[t:Select a recipient and at least one standard]].';return;
            }
            try{
                await api({...Object.fromEntries(form),op,projects:form.getAll('project').join(',')});
                await rights();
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
            row('[[t:Checked out]]',p.lock?.owner)+row('[[t:Status]]',v.retired?'[[t:Retired]]':p.state)+
            row('[[t:Description]]',p.description)+row('[[t:Profiles]]',Object.keys(p.model.profiles).join(', '))+'</dl>'+
            (v.canTag?'<form id="tagRelease" class="line">'+['[[t:Major]]','[[t:Minor]]','[[t:Revision]]'].map((title,i)=>
                '<label>'+title+'<input required type="number" min="0" max="999999999" name="part" value="'+
                (i===0?Number(v.version.split('.')[0])+1:0)+'"></label>').join('')+
                '<button class="primary">[[t:Tag release]]</button></form>':'')+
            (v.canRetire?cmd('retireStandard','[[t:Retire standard]]'):'')+
            (v.tags.length?tableView(['[[t:Version]]','[[t:Publication]]','[[t:Author]]','UTC','[[t:Checksum]]'],
                v.tags.map(t=>[t.version,t.revision,t.author,utc(t.time),t.checksum].map(esc))):'')+
            (v.archives.length?'<h2>[[t:Saved change sets]]</h2>'+v.archives.map(a=>
                '<p><button data-archive="'+esc(a.id)+'">'+esc(a.label)+'</button> '+esc(a.owner+' · '+utc(a.time))+'</p>').join('')+
                '<div id="archiveDetails"></div>':'');
        const request=data=>api({project:p.id,generation:p.generation,...data});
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
    return {work,catalogue,versions};
})();
