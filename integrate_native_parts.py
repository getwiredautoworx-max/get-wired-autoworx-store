"""Integrate newly approved parts into the existing storefront, not a parallel catalogue."""
import json, re
from pathlib import Path
from collections import Counter
from urllib.parse import quote
from html import escape

ROOT_AUTO='ba263c9f-d038-48bd-bca0-944f3ebdc5e9'
ROOT_AUDIO='1a13bc42-4f54-44f6-9658-36d141b77f4b'
CAR_AUDIO='e3d19d20-fb46-426c-9f64-221d863add0b'
ACCESSORIES='8d3c2e91-8b57-4b2c-9a7d-3f0f6a2b4c11'
MAPPING={'Car Aerials':('b0b4c7d1-2f68-4c8a-9e51-6d2a3f7b8c90','Aerials',ACCESSORIES),'Automotive Globes':('89595653-97d4-4b18-ba69-117547d32ed0','Automotive Globes',ROOT_AUTO),'Fuel Pumps':('owner-auto-fuel-pumps','Fuel Pumps',ROOT_AUTO)}
def replace(s,old,new):
    assert old in s, ('Missing native integration anchor',old[:120])
    return s.replace(old,new,1)
def update(out):
    out=Path(out)
    payload=out/'assets/new-parts-review.json'
    data=json.loads(payload.read_text())
    rows=data['records']
    counts=Counter()
    art={}
    from add_fuses import CATEGORY as FUSES,COUNTS as FUSE_COUNTS
    fuse_parent='owner-auto-fuses'
    fuse_map={label:('owner-fuse-'+re.sub(r'[^a-z0-9]+','-',label.lower()).strip('-'),label,fuse_parent) for label in FUSE_COUNTS}
    mappings={**MAPPING,**fuse_map}
    for p in rows:
        cid,label,parent=fuse_map[p['subcategory']] if p['category']==FUSES else MAPPING[p['category']]
        p['categoryId']=cid
        counts[cid]+=1
        art.setdefault(cid,p['imageUrl'])
    payload.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    tree=out/'assets/category-tree.json'
    taxonomy=json.loads(tree.read_text())
    cats=taxonomy['categories']
    byid={c['id']:c for c in cats}
    for c in cats:
        c['direct_active_products']=0
    byid[CAR_AUDIO]['direct_active_products']=619
    if fuse_parent not in byid:
        c={'id':fuse_parent,'name':FUSES,'slug':'automotive-fuses-circuit-protection','parent_id':ROOT_AUTO,'active':True,'sort_order':51,'direct_active_products':0,'imageUrl':art[fuse_map['Standard Blade Fuses'][0]]}
        cats.append(c);byid[fuse_parent]=c
    for key,(cid,name,parent) in mappings.items():
        if cid not in byid:
            c={'id':cid,'name':name,'slug':re.sub(r'[^a-z0-9]+','-',name.lower()).strip('-'),'parent_id':parent,'active':True,'sort_order':50,'direct_active_products':0}
            cats.append(c);byid[cid]=c
        c=byid[cid]
        assert c['parent_id']==parent
        c.update(name=name,direct_active_products=counts[cid],imageUrl=art[cid],nativeParts=True)
    byid[ACCESSORIES]['imageUrl']=art[MAPPING['Car Aerials'][0]]
    byid[ROOT_AUTO]['imageUrl']=art[MAPPING['Automotive Globes'][0]]
    tree.write_text(json.dumps(taxonomy,ensure_ascii=False),encoding='utf-8')
    assert sum(c['direct_active_products'] for c in cats)==1156
    # Native homepage product model, global search, category grid and product detail.
    f=out/'index-new.html';h=f.read_text()
    h=replace(h,"const isOwnerPreview=new URLSearchParams(location.search).get('ownerPreview')==='1';","const isOwnerPreview=true;")
    h=replace(h,"const preview=new URLSearchParams(location.search).get('ownerPreview')==='1';","const preview=true;")
    h=replace(h,"products=existing.concat(audioProducts);window.gwProducts=products;","""const partsResponse=await fetch('assets/new-parts-review.json',{cache:'no-store'});
 if(!partsResponse.ok)throw Error('Parts catalogue unavailable');
 const partRows=(await partsResponse.json()).records;
 const nativeParts=partRows.map(p=>({id:'owner-parts-'+p.publicSku,category_id:p.categoryId,name:p.title,public_sku:p.publicSku,description:p.description,price:null,priceDisplay:p.priceDisplay,brand:p.brand,stock_quantity:0,image_url:p.imageUrl,specifications:{...p.specifications,...p.fitment,Category:p.category,Type:p.subcategory},compatible_vehicles:Object.keys(p.fitment||{}).length?[Object.values(p.fitment).filter(Boolean).join(' · ')]:[],featured:false,ownerPreviewOnly:true,nativePart:true}));
 products=audioProducts.concat(existing,nativeParts);window.gwProducts=products;window.gwOpenProduct=openProduct;""")
    h=replace(h,"function categoryArt(c){","function categoryArt(c){\n if(c.imageUrl)return '<span class=\"catArt\"><img src=\"'+esc(c.imageUrl)+'\" alt=\"'+esc(c.name)+' product\" loading=\"lazy\"></span>';")
    h=replace(h,"<small>Browse subcategories and products</small>","<small>'+categoryProductCount(c.id)+' products · Browse subcategories</small>")
    h=replace(h,"<small>Browse brands and product types</small>","<small>'+categoryProductCount(audioId)+' products · Browse brands and product types</small>")
    h=replace(h,"applyShopControls(products,false);document.getElementById('shopResultCount').textContent=products.length+' review-only listings';","""const requestedCategory=new URLSearchParams(location.search).get('category');
 const selected=categories.find(c=>c.id===requestedCategory);
 const list=selected?products.filter(p=>ids(selected.id).includes(p.category_id)):products;
 if(selected){document.querySelector('#shop .sectionTitle h2').textContent=selected.name.toUpperCase();document.title=selected.name+' | Get Wired AutoWorx';}
 applyShopControls(list,false);document.getElementById('shopResultCount').textContent=list.length+' products';if(selected)document.getElementById('shop').scrollIntoView();""")
    h=replace(h,"const fitmentRequired=categoryRootId(p.category_id)==='6cc56033-b0a9-4f25-b207-aeeb341a1c47';","const fitmentRequired=p.nativePart||categoryRootId(p.category_id)==='6cc56033-b0a9-4f25-b207-aeeb341a1c47';")
    h=replace(h,"data-product-brand>${esc(productBrandLabel(p))}</p>","data-product-brand>${esc(productBrandLabel(p))}</p>${p.nativePart?'<p class=\"productFitment\">SKU: '+esc(p.public_sku)+'</p>':''}")
    h=replace(h,"<div class=\"productBrand\">${esc(productBrandLabel(p))}</div>${desc}","<div class=\"productBrand\">${esc(productBrandLabel(p))}</div>${p.nativePart?'<p class=\"productFitment\">SKU: '+esc(p.public_sku)+'</p>':''}${desc}")
    h=replace(h,"p.priceDisplay?'CHECK AVAILABILITY':'REQUEST PRICE'","Number.isFinite(p.price)&&p.price>0?'CHECK AVAILABILITY':'REQUEST PRICE'")
    h=replace(h,"p.priceDisplay?'CHECK AVAILABILITY':'REQUEST PRICE'","Number.isFinite(p.price)&&p.price>0?'CHECK AVAILABILITY':'REQUEST PRICE'")
    h=replace(h,"location.href='category.html?id='+encodeURIComponent(f.dataset.filter)","location.href='preview-category.html?id='+encodeURIComponent(f.dataset.filter)")
    f.write_text(h)
    # Existing category template: populated children only, no resurrected historical pilots.
    f=out/'preview-category.html';h=f.read_text()
    h=replace(h,"const artMarkup=c.audioBrand?","const artMarkup=c.imageUrl?'<img src=\"'+esc(c.imageUrl)+'\" alt=\"'+esc(label)+' product\" loading=\"eager\">':c.audioBrand?")
    h=replace(h,"let href=autoElectricalRoutes[c.id]||audioRoutes[c.id]||'';","let href=c.nativeParts?'index-new.html?ownerPreview=1&category='+encodeURIComponent(c.id)+'#shop':autoElectricalRoutes[c.id]||audioRoutes[c.id]||'';")
    h=replace(h,"<a href=\"preview-store.html\">Home</a>","<a href=\"index-new.html?ownerPreview=1\">Home</a>")
    start=h.index('if(!current){const roots=ROOTS.map')
    end=h.index('}catch(e){console.error',start)
    h=h[:start]+"""if(!current){const roots=ROOTS.map(([label,cid])=>{const c=byId.get(cid);return c?{...c,label,count:total(c)}:null}).filter(c=>c&&c.count>0);render(roots,'SHOP BY CATEGORY','Choose a main category to continue.');return}
document.title=current.name+' | Get Wired AutoWorx';document.getElementById('crumb').textContent=current.name;
if(current.nativeParts){location.replace('index-new.html?ownerPreview=1&category='+encodeURIComponent(current.id)+'#shop');return}
if(current.id==='e3d19d20-fb46-426c-9f64-221d863add0b'){location.replace('preview-audio.html?department=Car%20Audio&label=Car%20Audio%20%26%20Video');return}
const children=cats.filter(c=>c.parent_id===current.id&&total(c)>0);
if(children.length){render(children.map(c=>({...c,count:total(c)})),current.name,'Choose a subcategory to browse products.');return}
if(total(current)>0){location.replace('index-new.html?ownerPreview=1&category='+encodeURIComponent(current.id)+'#shop');return}
render([],'CATEGORY NOT POPULATED YET','No approved products are currently assigned to this category.');""" +h[end:]
    h=h.replace('STORE PREVIEW • ASC STOCK REMOVED • Current store stock records shown for review only','STORE PREVIEW • Catalogue products shown for review only')
    f.write_text(h)
    # Car audio department: make accessories an actual image-bearing category tile,
    # in the normal department UI, not a detached link or fictitious brand.
    f=out/'preview-audio.html';h=f.read_text()
    cid=MAPPING['Car Aerials'][0]
    tile='<section id="gwAudioAccessories" hidden><div class="sectionTitle"><h2>SHOP CAR AUDIO ACCESSORIES</h2></div><div class="audioTiles"><div class="audioTile"><button type="button" id="gwAerialCategory" aria-label="Aerials"><img class="departmentImage" src="'+escape(art[cid])+'" alt="Car aerials"><strong>Accessories / Aerials</strong><span>'+str(counts[cid])+' products</span></button></div></div></section>'
    h=replace(h,'<div class="sectionTitle"><h2 id="brandsHeading">CHOOSE A BRAND</h2></div>',tile+'<div class="sectionTitle"><h2 id="brandsHeading">CHOOSE A BRAND</h2></div>')
    h=replace(h,'function draw(){const directSearchRoute=!!query;',"""document.getElementById('gwAerialCategory').onclick=()=>location.href='preview-category.html?id="""+ACCESSORIES+"""';
function draw(){const directSearchRoute=!!query;document.getElementById('gwAudioAccessories').hidden=department!=='Car Audio'||!!query||routeParams.has('brand');""")
    f.write_text(h)
    # Retire old parallel catalogue and obsolete pilot paths; preserve bookmarks safely.
    legacy="""<!doctype html><html lang="en"><head><meta name="robots" content="noindex,nofollow"><title>Get Wired AutoWorx</title></head><body><a href="index-new.html?ownerPreview=1">Browse store</a><script>const c=new URLSearchParams(location.search).get('category');const ids="""+json.dumps({k:v[0] for k,v in MAPPING.items()} | {'Aerials':cid})+""";location.replace(ids[c]?'index-new.html?ownerPreview=1&category='+encodeURIComponent(ids[c])+'#shop':'preview-category.html?id="""+ROOT_AUTO+"""');</script></body></html>"""
    for name in ('new-parts-preview.html','preview-asc-sample.html','preview-auto-electrical.html'):
        (out/name).write_text(legacy)
    # Ensure no detached navigation banner persists.
    for name in ('owner-preview.html','index-new.html','preview-audio.html','preview-category.html'):
        assert 'aria-label="New parts categories"' not in (out/name).read_text()
    return {'native_category_counts':dict(counts),'total_native_products':1156}
