import {sha256Hex} from './sha256.mjs';

const ordered = rows => rows.sort((a,b)=>a.position-b.position);
function group(rows, key) {
  const groups = new Map();
  for (const row of rows) {
    if (!groups.has(row[key])) groups.set(row[key], []);
    groups.get(row[key]).push(row);
  }
  return groups;
}

export function definitions(data) {
  const chunks = group(data.DefinitionChunks, 'definition_id');
  return new Map(data.Definitions.map(({id,payload})=>{
    const suffix = ordered(chunks.get(id)||[]).map(r=>r.payload).join('');
    return [id, JSON.parse(payload + suffix)];
  }));
}

export function verifyExtended(d, check) {
  const grouped = [[d.TemplateParts,'owner_id'], [d.ClassTemplates,'class_id'],
                   [d.DefinitionChunks,'definition_id']];
  for (const [rows,key] of grouped) {
    for (const [id,items] of group(rows,key)) {
      check(ordered(items).every((r,i)=>r.position===i+1), 'position · '+id);
    }
  }
  const hashes = [];
  for (const [name,rows] of Object.entries(d)) {
    for (const row of rows) {
      const obj = {};
      for (const k of Object.keys(row).sort()) if (k!=='package_id') obj[k]=row[k];
      hashes.push(sha256Hex(JSON.stringify([name,obj])));
    }
  }
  check(sha256Hex(hashes.sort().join(''))===d.Manifest[0].package_id,'Synapse 2 · package_id');
  let defs;
  try { defs=definitions(d); } catch { check(false,'Definitions · JSON'); }
  for (const row of d.Definitions) check(row.kind===row.id.split('/')[0],'Definitions · '+row.id);
  const parents=new Map(d.Hierarchy.map(r=>[r.child_id,r.parent_id]));
  for (const row of d.Classes) {
    const seen=new Set();
    for (let id=row.id;id;id=parents.get(id)) {
      check(!seen.has(id),'Hierarchy · '+id);
      seen.add(id);
    }
  }
  const props=new Map();
  for (const r of d.ClassProperties) {
    check(r.definition_id==='property/'+r.assigned_at_id+'/'+r.attribute_id, 'ClassProperties · '+r.id);
    props.set(r.class_id+'/'+r.attribute_id,defs.get(r.definition_id));
  }
  const parts=group(d.TemplateParts,'owner_id');
  for (const r of d.ClassTemplates) {
    const link=defs.get(r.assignment_id), template=defs.get(r.template_id);
    const at='ClassTemplates · '+r.id;
    check(link?.Target==='class/'+r.assigned_at_id && link.Template===r.template_id &&
          (link.ApplicableFor??template?.ApplicableFor??'None')===r.purpose,at);
    check(r.purpose.includes('Validation') ? !!r.expression!==!!r.limitation :
          !r.expression && !r.limitation, at);
    if (r.expression) {
      check(r.expression.length<=2048 && r.expression.startsWith('^') && r.expression.endsWith('$'),at);
      try { new RegExp(r.expression); } catch { check(false,at); }
    }
    const children=parts.get(r.id)||[];
    check(template?.RegularExpression ? !children.length : !!children.length,at);
    for (const p of children) {
      const occurrence=defs.get(p.occurrence_id);
      check(occurrence?.Template===r.template_id && occurrence.Element===p.element_id &&
            (!p.attribute_id || props.has(r.class_id+'/'+p.attribute_id)), 'TemplateParts · '+p.id);
      let settings;
      try { settings=JSON.parse(p.settings); } catch { check(false,'TemplateParts · JSON'); }
      check((settings.SequenceScope??null)===p.sequence_scope &&
            (settings.SequenceId??null)===p.sequence_id, 'TemplateParts · '+p.id);
    }
  }
}

// A failed match is inconclusive when a validation alternative cannot run here.
export function effectiveRules(d) {
  const rules=new Map(d.ClassRules.map(r=>[r.class_id,r]));
  for (const [id,rows] of group(d.ClassTemplates,'class_id')) {
    const applicable=ordered(rows).filter(r=>r.purpose.includes('Validation'));
    if (!applicable.length) continue;
    const base=rules.get(id);
    const alternatives=[...(base?[base.expression]:[]),...applicable.map(r=>r.expression).filter(Boolean)];
    const expression={alternatives,partial:applicable.some(r=>r.limitation)};
    rules.set(id,{id, class_id:id, expression, rule_id:[base?.rule_id,...applicable.map(r=>r.template_id)]
      .filter(Boolean).join(' / '),assigned_at_id:[...new Set([base?.assigned_at_id,
        ...applicable.map(r=>r.assigned_at_id)].filter(Boolean))].join(' / ')});
  }
  return rules;
}

export function matcher(expression,fullPattern) {
  if (typeof expression==='string') return fullPattern(expression);
  const patterns=expression.alternatives.map(fullPattern);
  return {test:code=>code.length>512 ? null : patterns.some(re=>re.test(code)) ? true :
    expression.partial ? null : false};
}
