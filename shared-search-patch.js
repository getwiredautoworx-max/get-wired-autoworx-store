function gwSearchTerms(value){
 return normSearch(value).replace(/\b(?:ignition )?coil packs?\b/g,'ignition coil').replace(/\bsteering wheel covers\b/g,'steering wheel cover').replace(/\bseat covers\b/g,'seat cover');
}
function gwBuildSearchIndex(rows){
 return rows.map(p=>{
  const name=gwSearchTerms(p.name);
  const identifiers=[p.public_sku,p.model_number,p.modelNumber,p.specifications?.Model,p.specifications?.model_number].map(normSearch).filter(Boolean);
  const hay=gwSearchTerms([p.name,...identifiers,p.brand,p.description,text(p.compatible_vehicles),text(p.specifications)].filter(Boolean).join(' '));
  return {p,name,identifiers,compact:identifiers.map(s=>s.replace(/ /g,'')),hay,words:[...new Set(hay.split(/\s+/).filter(Boolean))]};
 });
}
function gwRankSearch(index,query){
 const q=gwSearchTerms(query);if(!q)return [];
 const compact=q.replace(/ /g,'');
 const exact=index.filter(r=>r.identifiers.includes(q)||(compact.length>=4&&/\d/.test(compact)&&r.compact.includes(compact)));
 if(exact.length)return exact.map(r=>r.p);
 const terms=q.split(/\s+/).filter(Boolean);
 return index.map(r=>{
  let score=0;
  for(const t of terms){
   let best=0;
   if(r.hay.includes(t))best=30;
   else if(t.length>=4&&!/\d/.test(t)&&r.words.some(w=>Math.abs(w.length-t.length)<=Math.max(1,Math.floor(t.length/4))&&w.length>=3&&editDistance(t,w)<=Math.max(1,Math.floor(t.length/4))))best=12;
   if(!best)return null;
   score+=best;
  }
  if(r.identifiers.some(s=>s.includes(q)))score+=180;
  if(r.name===q)score+=500;else if(r.name.includes(q))score+=140;
  if(r.p.featured)score+=2;
  return {p:r.p,score};
 }).filter(Boolean).sort((a,b)=>b.score-a.score||String(a.p.name).localeCompare(String(b.p.name))).map(x=>x.p);
}
let gwSearchIndexSource=null,gwSearchIndex=[];
function gwRankCatalogueProducts(rows,query){
 if(!Array.isArray(rows)||!rows.length)return [];
 if(gwSearchIndexSource!==rows||gwSearchIndex.length!==rows.length){gwSearchIndex=gwBuildSearchIndex(rows);gwSearchIndexSource=rows;}
 return gwRankSearch(gwSearchIndex,query);
}
window.gwRankCatalogueProducts=gwRankCatalogueProducts;
function search(q){
 q=normSearch(q);clearTimeout(searchTimer);
 searchTimer=setTimeout(()=>{
  if(!q){document.getElementById('shop').classList.remove('visible');render('featuredGrid',products.filter(p=>p.featured).slice(0,4));return}
  show(gwRankCatalogueProducts(products,q));
 },180);
}
