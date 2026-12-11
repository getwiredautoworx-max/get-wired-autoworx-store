(()=>{const home=()=>document.body.classList.contains('gwPageHome');const go=(action,query='')=>{location.href='index-new.html?ownerPreview=1&gwAction='+encodeURIComponent(action)+(query?'&gwQuery='+encodeURIComponent(query):'')};
function search(query=''){if(home()&&typeof window.openPartSearch==='function'){window.openPartSearch(query);return}go('search',query)}
function cart(){if(home()){const p=document.getElementById('cartPanel');if(p){p.classList.add('open');return}}go('cart')}
document.querySelectorAll('.gwUnifiedSearch').forEach(x=>x.addEventListener('click',()=>search()));
document.querySelectorAll('.gwUnifiedCart').forEach(x=>x.addEventListener('click',cart));
document.getElementById('gwReferenceSearch')?.addEventListener('submit',e=>{e.preventDefault();search(e.target.querySelector('input').value)});
if(home()){
const p=new URLSearchParams(location.search);const a=p.get('gwAction');if(a==='search'||a==='cart'){const run=()=>{if(a==='cart')cart();else search(p.get('gwQuery')||'')};if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',run,{once:true});else run()}
const badge=document.querySelector('.cart .badge');if(badge){const sync=()=>{document.querySelectorAll('[data-gw-cart-count]').forEach(x=>x.textContent=badge.textContent)};new MutationObserver(sync).observe(badge,{childList:true,subtree:true,characterData:true});sync()}
}

// Long technical data remains available but doesn't crowd the product listing.
const enhance=()=>{for(const spec of document.querySelectorAll('#content article.product .technicalSpecs')){if(spec.closest('details'))continue;const details=document.createElement('details');details.className='gwSpecsToggle';const summary=document.createElement('summary');summary.textContent='Technical specifications & features';details.append(summary);spec.before(details);details.append(spec)}
for(const img of document.querySelectorAll('#types .typeCard img')){if(img.dataset.gwFallback)continue;img.dataset.gwFallback='1';img.addEventListener('error',()=>{if(img.src.endsWith('/assets/gw-shell/audio.webp'))return;const label=img.alt||'';const choices=[[/amplif/i,'amplifiers'],[/speaker|tweeter/i,'speakers-components'],[/subwoofer/i,'subwoofers'],[/head unit|media/i,'head-units'],[/camera|monitor/i,'cameras-monitors'],[/signal|crossover/i,'signal-processing'],[/harness|trim/i,'harnesses-trims'],[/accessor|wiring|cable/i,'cables-mounts-accessories']];const match=choices.find(x=>x[0].test(label));img.onerror=null;img.src=match?'assets/audio-types/'+match[1]+'.svg':'assets/gw-shell/audio.webp';img.addEventListener('error',()=>{img.onerror=null;img.src='assets/gw-shell/audio.webp'},{once:true})},{once:true})}};
let scheduled=false;new MutationObserver(()=>{if(scheduled)return;scheduled=true;requestAnimationFrame(()=>{scheduled=false;enhance()})}).observe(document.querySelector('main')||document.body,{childList:true,subtree:true});enhance();
// Preserve links to category/brand/product pages inside owner iframe; every page uses unified shell.
})();