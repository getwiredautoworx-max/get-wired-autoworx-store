"""Display exact rand savings from the verified VAT-inclusive price policy."""
from pathlib import Path
import json
def replace(s,old,new,count=1):
    assert s.count(old)>=count,('Missing savings anchor',old[:120])
    return s.replace(old,new,count)
def update(out):
    out=Path(out)
    js="""(function(g){
function cents(v){return typeof v==='number'&&Number.isFinite(v)&&v>=0?Math.round(v*100):null}
function format(c){return 'R'+Math.floor(c/100).toLocaleString('en-US')+(c%100?'.'+String(c%100).padStart(2,'0'):'')}
function amount(p){if(!p||![5,10].includes(p.discountPercent))return 0;const r=cents(p.recommendedPrice),s=cents(p.reviewPrice??p.price);return r!==null&&s!==null&&s>0&&r>s?r-s:0}
function label(p){const n=amount(p);return n?format(n)+' OFF':''}
function markup(p){const n=amount(p);if(!n)return '';return '<div class="gw-discount"><del class="gw-original-price">RRP '+format(cents(p.recommendedPrice))+'</del> <span class="gw-saving" data-saving-cents="'+n+'">'+label(p)+'</span></div>'}
g.gwSavings={amount,label,markup};
})(window);
"""
    (out/'assets/gw-savings.js').write_text(js)
    with (out/'assets/gw-premium-shell.css').open('a') as f:f.write("""
.gw-discount{display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin:5px 0 9px;text-align:left;line-height:1.35}
.gw-discount .gw-original-price{color:#46566a!important;font-size:13px!important;opacity:1!important;font-weight:600}
.gw-discount .gw-saving{display:inline-block;color:#a91429!important;background:#fff0f1;border:1px solid #e6a7ae;border-radius:5px;padding:4px 7px;font-size:14px!important;font-weight:900!important;opacity:1!important;white-space:nowrap}
.partSearchResult .gw-discount{margin:4px 0}.partSearchResult .gw-original-price{color:inherit!important}
@media(max-width:700px){.gw-discount .gw-saving{font-size:13px!important}.gw-discount .gw-original-price{font-size:12px!important}}
""")
    tag='<script src="assets/gw-savings.js"></script>'
    f=out/'index-new.html';h=f.read_text()
    h=replace(h,'</head>',tag+'</head>')
    h=replace(h,'data-product-price>${esc(advertisedPrice(p))}</div>','data-product-price>${esc(advertisedPrice(p))}</div>${window.gwSavings.markup(p)}')
    h=replace(h,'class="detailPrice productPrice">${esc(advertisedPrice(p))}</div>','class="detailPrice productPrice">${esc(advertisedPrice(p))}</div>${window.gwSavings.markup(p)}')
    h=replace(h,"class=\"miniPrice\">'+(esc(advertisedPrice(x)))+'</div></div>'","class=\"miniPrice\">'+(esc(advertisedPrice(x)))+'</div>'+window.gwSavings.markup(x)+'</div>'")
    h=replace(h,"escapeHtml(advertisedPrice(p))+'</small></div><button type=\"button\" data-view-part","escapeHtml(advertisedPrice(p))+'</small>'+window.gwSavings.markup(p)+'</div><button type=\"button\" data-view-part")
    f.write_text(h)
    f=out/'preview-audio-products.html';h=f.read_text()
    h=replace(h,'</head>',tag+'</head>')
    old="if(p.discountPercent>0){const saving=document.createElement('p');saving.className='gw-rrp';saving.textContent='RRP R'+p.recommendedPrice.toFixed(2)+' · Save '+p.discountPercent+'%';body.append(saving)}"
    h=replace(h,old,'')
    h=replace(h,'body.append(title,meta,desc,price);','body.append(title,meta,desc,price);body.insertAdjacentHTML("beforeend",window.gwSavings.markup(p));')
    h=replace(h,"card.className='product';","card.className='product';card.dataset.catalogueModel=p.modelNumber||'';")
    f.write_text(h)
    f=out/'preview-audio.html';h=f.read_text()
    h=replace(h,'</head>',tag+'</head>')
    old='"<p class=\'productPrice\' data-product-price>"+safe(audioPriceLabel(p))+"</p>"'
    h=replace(h,old,old+'+window.gwSavings.markup(p)')
    f.write_text(h)
    f=out/'assets/progressive-store-enhancements.js'
    if f.exists():
        h=f.read_text()
        old="(' · Price On Request · Availability to confirm')+'</small></div>'"
        new="(' · '+esc(p.priceDisplay||'Price On Request')+' · Availability to confirm')+'</small>'+(d.defaultView.gwSavings?.markup(p)||'')+'</div>'"
        h=replace(h,old,new)
        f.write_text(h)
    marker=out/'qa-build-result.json';m=json.loads(marker.read_text());m['discount_display']='exact-rand-off-v1';marker.write_text(json.dumps(m))
    print('PLANETWORLD_RAND_SAVINGS_UI_READY',flush=True)
if __name__=='__main__':update('stocked-preview')
