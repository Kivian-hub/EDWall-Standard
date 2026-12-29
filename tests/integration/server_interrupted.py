"""Synthetic roles and offline verification of the server's refusal receipts."""
from pathlib import Path
import json,sys,sqlite3
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from src.server.access import exclusive
from src.demo import sample_plant
root=Path(sys.argv[1])
if len(sys.argv)>2:
 from src.support import server
 request=json.loads((root.parent/'actions.json').read_bytes())
 db=sqlite3.connect((root/'support.sqlite').as_uri()+'?mode=ro',uri=True)
 data={r[0]:dict(operation=r[1],status=r[2]) for r in db.execute('select number,operation,status from receipts')}
 for item in request['receipts']:
  expected=item['operation'] if item['operation'] in server.ACTIONS else 'request'
  assert data[item['number']]==dict(operation=expected,status=item['status']), (item,data[item['number']])
  item['record']=server.lookup(root,item['number'])
  assert 'Access denied' in item['record'] or 'Changes conflict' in item['record']
 assert request['receipts']
 (root.parent/'joined.json').write_text(json.dumps(request,ensure_ascii=False,indent=2),encoding='utf8')
 from tools.ids_export import load
 rows=[load(path) for path in sorted(root.parent.glob("*.zip"))]
 assert len(rows)==4 and all(item==rows[0] for item in rows)
 assert rows[0]['Manifest'][0]['revision']=='R2'
 assert {r["project_id"] for r in rows[0]["Manifest"]}=={request['project']}
 print('Resolved',len(request['receipts']),'request references',len(data),'records')
else:
 root.mkdir()
 with exclusive(root) as office:
  key=sample_plant(office.store).id
  hidden=office.store.create('Separate organization','OFFSITE').id
  creds={}
  for who,role in [('operator','editor'),('observer','reader'),('reviewer','reviewer'),('guest','reader'),('admin','reader')]:
   creds[who]=office.issue(who)
   office.grant(hidden if who=='guest' else key,who,role)
  office.set_role('admin','Administrator')
  office.set_role('observer','Reader')
  print(json.dumps(dict(tokens=creds,project=key,hidden=hidden)))
