'use strict';
let capacity;
const management=(()=>{
    const cmd=(op,text)=>'<button type="button" data-command="'+op+'">'+esc(text)+'</button>';
    const operations={take:'Взять в работу',saveWork:'Сохранить сейчас',accept:'Принять правки',
        discard:'Отбросить правки',recover:'Сохранить и снять блокировку',undo:'Отменить последнюю правку',
        edit:'Изменение атрибута',apply:'Правка модели',link:'Добавлен ярлык',unlink:'Удалён ярлык',move:'Перенесён ярлык',permission:'Доступ'};
    function work(p){
        const l=p.lock, mine=l?.owner===el('identity').textContent;
        const host=el('work');
        host.hidden=p.reference||!p.take&&!l;
        host.innerHTML=l?'<strong>'+esc('В работе · '+l.owner)+'</strong>'+
            (mine&&p.take?'<small>Автосохранение · '+esc(l.saved.slice(11,19))+' UTC</small>'+
            cmd('saveWork',operations.saveWork)+(l.undo?cmd('undo',operations.undo):'')+
            (l.base===l.generation?cmd('discard','Освободить'):cmd('accept',operations.accept)+cmd('discard',operations.discard)):
            capacity==='Administrator'?cmd('recover',operations.recover):''):p.take?cmd('take',operations.take):'';
    }
    async function execute(op){
        const p=current;
        let reason='';
        if(op==='recover'){
            reason=prompt('Название сохраняемого набора правок')?.trim();
            if(!reason)return;
        }
        if(op==='discard'&&p.lock.generation!==p.lock.base&&!confirm('Отбросить весь набор правок?'))return;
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
                (edit&&places[k]?'<div class="line">'+cmd('link','＋ Ярлык')+(!child?cmd('folder','＋ Папка'):'')+
                    (tree.folders[k]?cmd('removeFolder','Удалить папку'):'')+'</div>':'')+'</details>';
        }
        host.insertAdjacentHTML('beforeend',(p.reference?'<p>CFIHOS Extended · эталон</p>':'')+
            entries(tree.system).map(([k,t])=>folder(k,t)).join('')+
            entries(tree.folders).filter(([,f])=>!f.parent).map(([k,f])=>folder(k,f.title)).join('')+
            (edit?cmd('folder','＋ Корневая папка'):'')+
            '<h2>Журнал изменений</h2>'+p.events.slice(0,200).map(e=>'<p>'+esc(e.revision+' · '+states[e.state]+' · '+e.author)+
            '<small>'+esc(e.time.slice(0,16).replace('T',' ')+' UTC')+'</small>'+esc(e.reason)+'</p>').join('')+
            (p.operations||[]).map(([user,op,time,note])=>'<p>'+esc(operations[op]||op)+' · '+esc(user)+
                '<small>'+esc(time.slice(0,16).replace('T',' ')+' UTC')+'</small>'+esc(note)+'</p>').join(''));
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
            const title=op==='folder'?prompt('Название папки')?.trim():'';
            if(op==='folder'&&!title)return;
            if(op==='removeFolder'&&!confirm('Удалить пустую папку?'))return;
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
        const subjects={Everyone:'Everyone',...users,...Object.fromEntries(entries(a.teams).map(([id,t])=>['@'+id,'Группа · '+t]))};
        const captions={read:'Чтение',write:'Изменение',profile:'Настройки получателя'};
        const decisions={allow:'Разрешить',deny:'Запретить',reset:'Снять правило'};
        d.innerHTML='<div class="line"><h2>Управление доступом</h2>'+cmd('close','Закрыть')+'</div>'+
            '<form>'+pair(input('title','Новая группа'),cmd('team','Создать группу'))+
            pair(select('team','Группа',a.teams),select('name','Пользователь',users))+
            '<div class="line">'+cmd('join','Добавить участника')+cmd('leave','Исключить')+cmd('removeTeam','Удалить группу')+'</div>'+
            entries(a.teams).map(([id,title])=>hint(title+' · '+a.members.filter(([k])=>id===k).map(([,n])=>n).join(', '))).join('')+
            '<h3>Стандарты</h3>'+entries(a.projects).map(([key,title])=>'<label><input type="checkbox" name="project" value="'+esc(key)+'" '+(current?.id===key?'checked':'')+'>'+esc(title)+'</label>').join('')+
            select('subject','Пользователь или группа',{'':'Выберите получателя',...subjects},'',true)+pair(select('right','Право',captions),select('decision','Действие',decisions))+
            cmd('permission','Применить к выбранным')+'<output></output></form>'+
            tableView(['Стандарт','Кому','Право','Решение','Автор · UTC'],a.rights.map(([k,s,r,v,u,t])=>
                [a.projects[k],subjects[s],captions[r],decisions[v],u+' · '+t.slice(0,16)].map(esc)));
        if(!d.open)d.showModal();
        d.querySelector('form').onsubmit=e=>e.preventDefault();
        d.onclick=async e=>{
            const op=e.target.dataset.command;
            if(!op)return;
            if(op==='close'){d.close();return run(()=>refresh())();}
            if(op==='removeTeam'&&!confirm('Удалить группу и её правила доступа?'))return;
            const form=new FormData(d.querySelector('form'));
            if(op==='permission'&&(!form.get('subject')||!form.get('project'))){
                d.querySelector('output').textContent='Укажите получателя и хотя бы один стандарт.';return;
            }
            try{
                await api({...Object.fromEntries(form),op,projects:form.getAll('project').join(',')});
                await rights();
            }catch(err){d.querySelector('output').textContent=err.message;}
        };
    }
    el('manageAccess').onclick=run(rights);
    return {work,catalogue};
})();
