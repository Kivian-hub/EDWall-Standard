import {definitions} from '../extended.mjs';
import {currentLanguage} from './i18n.js';
import ru from './extended-ru.json';

export function showDetails(container,d,cls,node) {
  if (!cls) return;
  const text=s=>currentLanguage()==='ru'?ru[s]||s:s;
  const defs=definitions(d);
  const target='class/'+cls.id;
  const lineage=new Set([target]);
  const parent=new Map(d.Hierarchy.map(r=>[r.child_id,r.parent_id]));
  for(let id=parent.get(cls.id);id;id=parent.get(id)) lineage.add('class/'+id);
  const labels=new Map(d.Attributes.map(a=>[a.id,JSON.parse(a.format).code]));
  const byOrder=rows=>rows.sort((a,b)=>a.position-b.position);
  function section(title,items,render) {
    if (!items.length) return;
    const details=node('details',null,'soma-v2');
    details.append(node('summary',text(title)+' · '+items.length));
    for (const item of items) render(details,item);
    container.append(details);
  }
  const value=(el,s)=>{
    const line=node('code',s);
    line.setAttribute('translate','no');
    line.style.cssText='display:block;white-space:pre-wrap;overflow-wrap:anywhere';
    el.append(line);
  };
  section('Naming templates',byOrder(d.ClassTemplates.filter(r=>r.class_id===cls.id)),(el,t)=>{
    value(el,t.position+' · '+defs.get(t.template_id).Id+' · '+t.purpose);
    if (t.limitation) {
      const reason=t.limitation==='dialect'?'This expression uses syntax outside the Synapse profile.':
        t.limitation==='length'?'This expression exceeds the Synapse length limit.':
        'This element needs a source constraint that Synapse can evaluate.';
      const warning=node('p',text('Validation unavailable')+' · '+text(reason)+' · '+t.limitation);
      warning.className='soma-warning';
      el.append(warning);
      el.open=true;
    }
    if (t.expression) value(el,t.expression);
    for (const p of byOrder(d.TemplateParts.filter(r=>r.owner_id===t.id))) {
      const row=JSON.parse(p.settings);
      value(el,[p.position,defs.get(p.element_id).Id,labels.get(p.attribute_id),row.FixedValue,
        row.RegularExpression,p.sequence_id,p.sequence_scope].filter(Boolean).join(' · '));
    }
  });
  section('Class properties',d.ClassProperties.filter(r=>r.class_id===cls.id),(el,p)=>{
    const spec=defs.get(p.definition_id);
    value(el,[labels.get(p.attribute_id),spec.type,spec.Presence,spec.validation,
      spec.constraint,spec.enumeration,spec.unit].filter(Boolean).join(' · '));
  });
  const members=[...defs].filter(([k,v])=>k.startsWith('membership/')&&v.Target===target);
  section('Taxonomy',members,(el,[,row])=>{
    let id=row.Node;
    const seen=new Set();
    while (id&&!seen.has(id)) {
      seen.add(id);
      value(el,id);
      for (const [key,r] of defs) if (key.startsWith('default/')&&r.Node===id)
        value(el,[r.Target,r.Value,r.Unit].filter(Boolean).join(' · '));
      id=defs.get(id)?.Parent;
    }
  });
  const forms=[...defs].filter(([k,v])=>k.startsWith('instance/') &&
    (v.Target===target || v.Inherit==='true' && lineage.has(v.Target)));
  section('Configuration',forms,(el,[id,inst])=>{
    value(el,inst.Id+' · '+inst.Schema);
    for (const [key,r] of defs) if (key.startsWith('formdata/') && r.Instance===id && r.Target===target)
      for (const [layout,rows] of Object.entries(r.Cells)) for (const [index,row] of rows.entries()) {
        value(el,layout+' · '+(index+1));
        for(const [field,v] of Object.entries(row)) value(el,(defs.get(field)?.Name||field)+' = '+v);
      }
  });
}
