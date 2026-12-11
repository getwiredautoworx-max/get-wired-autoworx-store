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
// Preserve links to category/brand/product pages inside owner iframe; every page uses unified shell.
})();