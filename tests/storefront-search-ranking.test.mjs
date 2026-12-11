import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const html=readFileSync(new URL('../index-new.html',import.meta.url),'utf8');
const source=html.slice(html.indexOf('function normSearch('),html.indexOf('let gwSearchIndexSource'));
const api=new Function('text',source+'return {gwBuildSearchIndex,gwRankSearch};')(v=>JSON.stringify(v??''));
const products=[{"name":"Ignition Coil Toyota","public_sku":"GWCS-118","description":"Toyota replacement coil","brand":"Carco"},{"name":"Ignition Coil Nissan","public_sku":"GWCS-119","description":"Nissan replacement coil"},{"name":"Steering Wheel Cover","public_sku":"GWSC-056"},{"name":"Kicker Amplifier","model_number":"46CXA4001","brand":"Kicker"},{"name":"Seat Cover","public_sku":"GWSC-001"}];
const cases=[["gwcs118",["GWCS-118"]],["GWCS-119",["GWCS-119"]],["coil packs toyota",["GWCS-118"]],["steering wheel covers",["GWSC-056"]],["46cxa4001",["46CXA4001"]],["seat covers",["GWSC-001"]],["igniton coil nissan",["GWCS-119"]],["GWCS-999",[]],["2024",[]]];
const index=api.gwBuildSearchIndex(products);
for(const [q,want] of cases)assert.deepEqual(api.gwRankSearch(index,q).map(p=>p.public_sku||p.model_number),want,q);
console.log('SEARCH_REGRESSION_PASS',cases.length);

const bridge=html.slice(html.indexOf('function normSearch('),html.indexOf('function search(q){'));
const host={};new Function('text','window',bridge)(v=>JSON.stringify(v??''),host);
for(const [q,want] of cases)assert.deepEqual(host.gwRankCatalogueProducts(products,q).map(p=>p.public_sku||p.model_number),want,q+' via shared ranking');
assert.ok(html.includes('const matches=window.gwRankCatalogueProducts(all,q).map(p=>({p}));'),'Find a Part uses same ranking');
assert.ok(html.includes('show(gwRankCatalogueProducts(products,q));'),'Store search uses same ranking');
assert.equal(host.gwRankCatalogueProducts([...products,{name:'Horn',public_sku:'GWEL-123'}],'GWEL123')[0].public_sku,'GWEL-123');
console.log('SHARED_STORE_AND_PART_SEARCH_PASS');
