"""Run the actual browser form handlers against a small deterministic DOM fixture."""

from pathlib import Path
import shutil
import unittest

from tests.unit.test_parity import node

ROOT = Path(__file__).resolve().parents[2] / "src/server"


def span(filename, start, stop):
    source = (ROOT / filename).read_text(encoding="utf-8")
    return source[source.index(start):source.index(stop, source.index(start))]


@unittest.skipUnless(shutil.which("node"), "Node.js is required to run the browser code")
class AttributeDraftTests(unittest.TestCase):
    def setUp(self):
        self.forms = """
const dirty=new Map();
const current={id:'P',actions:['edit'],attributes:{A:{code:'A',ru:'Flow'},B:{code:'B',ru:'Pressure'}}};
const elements={}, el=id=>elements[id]??={value:'',disabled:false,querySelectorAll:()=>[]};
function choose(key,name,note){
    const option={value:key};
    Object.assign(el('attribute'),{value:key,selectedOptions:[option]});
    el('name').value=name;
    el('reason').value=note;
    rememberInput();
    return option.textContent;
}
""" + span("discovery.js", "    function rememberInput()", "    function focusPending()")

    def test_confirming_one_attribute_preserves_other_edits_and_reasons(self):
        data = node(self.forms + """
const mark=choose('A','Расход','Note A');
choose('B','Pressure 2','Note B');
saved({attribute:'B',...dirty.get('B')});
console.log(JSON.stringify([mark,dirty.size,dirty.get('A'),dirty.has('B')]));
""", {})
        self.assertEqual(data[0], "• A · Flow")
        self.assertEqual(data[1], 1)
        self.assertEqual(data[2]["name"], "Расход")
        self.assertEqual(data[2]["reason"], "Note A")
        self.assertFalse(data[3])

    def test_late_acknowledgement_and_reverting_a_form(self):
        data = node(self.forms + """
choose('A','Pending','One');
const pending={attribute:'A',...dirty.get('A')};
choose('A','Typed during save','Two');
saved(pending);
const retained=dirty.get('A');
const reset=choose('A','Flow','');
console.log(JSON.stringify([retained.name,retained.reason,reset,dirty.size]));
""", {})
        self.assertEqual(data, ["Typed during save", "Two", "A · Flow", 0])

    def test_save_now_and_check_in_never_reset_an_unconfirmed_form(self):
        code = self.forms + """
const discovery={dirty:()=>dirty.size>0,focusPending:()=>{},isPending:k=>dirty.has(k)};
let calls=0,warnings=0,saving=false;
const warn=()=>warnings++, api=async()=>calls++,refresh=async()=>calls++;
el('fields').getClientRects=()=>[];
""" + span("app.js", "function canLeaveForm()", "let saving=")
        code += span("management.js", "    async function execute(op)", "    el('work').onclick")
        data = node(code + """
(async()=>{
    choose('A','Do not erase','Reason');
    for(const op of ['saveWork','accept','undo','redo','discard'])await execute(op);
    console.log(JSON.stringify([calls,warnings,el('name').value,el('reason').value,dirty.size]));
})();
""", {})
        self.assertEqual(data, [0, 5, "Do not erase", "Reason", 1])

    def test_failed_write_keeps_edited_values_and_releases_submit(self):
        code = self.forms + """
let refreshes=0;
async function api(){throw Error('Write failed')}
async function refresh(){refreshes++}
""" + span("app.js", "let saving=", "el('login').onsubmit")
        data = node(code + """
(async()=>{
    choose('B','Local value','Details');
    try{await save({op:'edit',project:'P',attribute:'B',...dirty.get('B')})}
    catch(e){console.log(JSON.stringify([e.message,saving,refreshes,dirty.get('B').name,el('commit').disabled]))}
})();
""", {})
        self.assertEqual(data, ["Write failed", False, 0, "Local value", False])
