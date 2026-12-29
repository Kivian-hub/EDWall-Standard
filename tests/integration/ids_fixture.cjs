'use strict';
// Offline verification of the one identifier property used by the synthetic pump fixture.
const {readFileSync} = require('node:fs');
const assert = require('node:assert/strict');
const ifc = require('web-ifc');
async function main() {
    const query = JSON.parse(readFileSync(0, 'utf8'));
    assert.equal(query.entity, 'IFCPUMP');
    assert.equal(query.datatype, 'IFCIDENTIFIER');
    const model = readFileSync(process.argv[2]);
    const api = new ifc.IfcAPI();
    await api.Init();
    const id = api.OpenModel(new Uint8Array(model));
    assert.ok(id >= 0);
    try {
        assert.equal(api.GetModelSchema(id), 'IFC4');
        const lines = type => {
            const ids = api.GetLineIDsWithType(id, type, false);
            return Array.from({length:ids.size()}, (_, i) => api.GetLine(id, ids.get(i)));
        };
        const seen = new Set(), results = [], links = lines(ifc.IFCRELDEFINESBYPROPERTIES);
        for (const item of [...lines(ifc.IFCPUMP), ...lines(ifc.IFCVALVE)]) {
            const entity = api.GetNameFromTypeCode(item.type).toUpperCase();
            const guid = item.GlobalId.value, tag = item.Tag.value;
            assert.ok(guid && !seen.has(guid));
            seen.add(guid);
            if (entity !== query.entity) {
                results.push({entity,guid,tag,status:'excluded'});
                continue;
            }
            const values = [];
            for (const link of links.filter(row => row.RelatedObjects.some(obj => obj.value === item.expressID))) {
                const set = api.GetLine(id, link.RelatingPropertyDefinition.value);
                if (set.Name.value !== query.set) continue;
                for (const ref of set.HasProperties) {
                    const prop = api.GetLine(id, ref.value);
                    if (prop.Name.value !== query.property) continue;
                    assert.equal(prop.type, ifc.IFCPROPERTYSINGLEVALUE);
                    assert.equal(prop.NominalValue.name, query.datatype);
                    assert.equal(typeof prop.NominalValue.value, 'string');
                    values.push(prop.NominalValue.value);
                }
            }
            assert.ok(values.length < 2);
            const status = !values.length ? 'missing' : query.allowed.includes(values[0]) ? 'checked' : 'invalid';
            results.push({entity,guid,tag,status,values});
        }
        assert.ok(results.some(item => item.status !== 'excluded'));
        process.stdout.write(JSON.stringify(results));
    } finally {
        api.CloseModel(id);
    }
}
main().catch(error => {console.error(error);process.exitCode=1;});
