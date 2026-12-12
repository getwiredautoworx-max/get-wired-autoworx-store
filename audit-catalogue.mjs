// Run with node audit-catalogue.mjs from the preview checkout. Private output only.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const read=p=>JSON.parse(readFileSync(p,'utf8'));
const dir='reviewed-catalogue-transfer/';
const index=read(dir+'index.json');
const rows=index.parts.filter(p=>p.name.startsWith('products-')).flatMap(p=>read(dir+p.name));
const categories=read(dir+'categories.json');
const mapping=read(dir+'identity-map.json');
const prices=read('festive-opening-deals.json').prices;
const pins=read('dec12-intake-pins.json');
function audit(rows,categories,mapping,prices,pins){
 const unique=(items,key)=>assert.equal(new Set(items.map(key)).size,items.length);
 const norm=x=>x.normalize('NFKC').trim().replace(/\s+/g,' ').toLowerCase();
 const cats=new Map(categories.map(c=>[c.id,c]));
 unique(categories,c=>c.id);
 unique(categories,c=>JSON.stringify([c.parent_id,norm(c.name)]));
 for(const c of categories){
  const path=new Set();
  for(let id=c.id;id;id=cats.get(id).parent_id){
   assert(cats.has(id)&&!path.has(id),id);
   path.add(id);
  }
 }
 assert.equal(rows.length,3726);
 assert.equal(Object.keys(mapping).length,rows.length);
 unique(rows,x=>x.public_sku);
 unique(rows,x=>norm(x.preview_reference));
 const titles=new Map(),parts=[],audio=[];
 for(const x of rows){
  assert.equal(mapping[x.preview_reference],x.public_sku);
  assert(cats.has(x.category_id),x.preview_reference);
  const k=norm(x.name);assert(k);
  if(!titles.has(k))titles.set(k,[]);
  titles.get(k).push(x.preview_reference);
  if(x.preview_reference.includes(':')){
   assert(Number.isFinite(Number(x.display_price))&&Number(x.display_price)>0);
   audio.push(x);
  }else{
   assert(x.image_path&&x.image_path.startsWith('assets/'));
   parts.push(x);
  }
 }
 unique(parts,x=>x.image_path);
 assert.equal(audio.length,619);
 const eligible=new Set(parts.map(x=>x.public_sku));
 assert.equal(Object.keys(prices).length,249);
 for(const [sku,price] of Object.entries(prices))assert(eligible.has(sku)&&Number.isInteger(price)&&price>0,sku);
 unique(pins.pins,p=>p.path);
 unique(pins.pins,p=>p.sha);
 assert.equal(pins.pins.length,39);
 assert.equal(pins.expected_source_rows-Object.keys(pins.holds).length,pins.expected_additions);
 assert.equal(rows.length+pins.expected_additions,pins.expected_total);
 return {baseline:rows.length,audio:audio.length,parts:parts.length,promotions:Object.keys(prices).length,
  repeated_titles_for_review:[...titles].filter(([,refs])=>refs.length>1)};
}
console.log(JSON.stringify(audit(rows,categories,mapping,prices,pins),null,2));
