import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {buildCandidateNavigation} from '../scripts/asc-candidate-navigation.mjs';
const p=JSON.parse(readFileSync(new URL('../catalogue-policies/asc-d9-coils-renault-suzuki-intake.json',import.meta.url)));
const rows=Object.values(p.stats).flatMap(g=>g.candidateSkuAllowlist.map(s=>({catalogueRef:s,publicSku:s})));
test('all exact candidates routed once and collection indexes separated',()=>{const a=buildCandidateNavigation(p,rows);assert.equal(a.products.length,366);assert.equal(new Set(a.products.map(x=>x.publicSku)).size,366);assert.equal(a.collections['Renault & Dacia'].length,95);assert.equal(a.collections.Suzuki.length,76);assert.equal(a.collections['Suzuki Outboard Spares'].length,16);assert.ok(a.products.every(x=>x.fitmentConfirmationRequired));for(const sku of ['GWSZ-165','GWSZ-166'])assert.equal(a.products.find(x=>x.publicSku===sku).department,'Marine');assert.ok(a.products.filter(x=>x.department==='Marine').every(x=>x.sourceCollection==='Suzuki Outboard Spares'));});
test('reject incomplete, held, duplicate source and duplicate public identity',()=>{for(const bad of [rows.slice(1),[...rows.slice(1),rows[1]],[...rows.slice(1),{catalogueRef:'GWCS-189',publicSku:'GWCS-189'}],[...rows.slice(1),{...rows[0],publicSku:rows[1].publicSku}]])assert.throws(()=>buildCandidateNavigation(p,bad));});
