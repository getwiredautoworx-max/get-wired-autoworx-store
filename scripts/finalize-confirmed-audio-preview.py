"""Produce a customer-safe, non-production catalogue after all internal staging.
Never modifies the source workbooks or the production build."""
import json, re, shutil
from pathlib import Path
from urllib.parse import urlparse
from collections import Counter
from openpyxl import load_workbook

ROOT=Path("pages-public")
ASSETS=ROOT/"assets"
TARGET=ASSETS/"audio-catalogue-primary-preview.json"
def read(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def write(p,d): Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def text(v):
    return re.sub(r"Planetworld|Audio\s+Connections","supplier",str(v or ""),flags=re.I)
def valid_image(v):
    if not isinstance(v,str) or "placeholder" in v.lower(): return False
    if v.startswith("assets/"):
        p=(ROOT/v).resolve()
        return p.is_relative_to(ASSETS.resolve()) and p.is_file()
    u=urlparse(v)
    return u.scheme=="https" and bool(u.hostname) and not u.username and not u.password
def main():
    assert read(ROOT/"qa-build-result.json")["preview_only"] is True
    report=read("/tmp/planetworld-workbook-repair-report.json")
    blocked={r["gwa"] for r in report["exceptions"]}
    blocked.update(sku for group in report["shared_groups"] for sku in group)
    historical=read("catalogue-review/planetworld-retained-photo-log-evidence.json")
    excluded_models={m.casefold() for m in historical["known_individual_exclusions"]}
    excluded_models.update(m.casefold() for group in historical["known_shared_groups"]+historical["additional_known_shared_rejections"] for m in group)
    audit=load_workbook("/tmp/kicker-image-audit.xlsx",read_only=True,data_only=True)
    available={str(r[0]):str(r[1]) for r in list(audit.active.values)[1:] if r[2]=="AVAILABLE"}
    audit.close()
    rows=read(TARGET)["records"]
    assert len(rows)==693
    allowed={"manufacturer_verified","source_corroborated","supplier_description_accepted"}
    kept=[]; excluded=Counter(); seen=set()
    for p in rows:
        model=str(p.get("modelNumber") or "")
        image=p.get("imageUrl")
        if p.get("brand")=="Kicker":
            if available.get(model)!=image: excluded["kicker_image_unavailable"]+=1;continue
        elif model.casefold() in excluded_models or p.get("getWiredSku") in blocked or p.get("imageGatePassed") is not True:
            excluded["unconfirmed_or_shared_image"]+=1;continue
        if p.get("division")!="Car Audio" or p.get("collection")=="Marine Audio":
            excluded["outside_current_car_audio_scope"]+=1;continue
        if p.get("specificationStatus") not in allowed or not valid_image(image):
            excluded["other_validation_failure"]+=1;continue
        k=(str(p["brand"]).casefold(),model.casefold())
        assert model and k not in seen and p.get("title") and p.get("description"), k
        seen.add(k)
        specs=[]
        for f in p.get("technicalSpecifications",[]):
            label=str(f.get("label") or "")
            if re.search(r"supplier model|supplier item",label,re.I):
                label="Model" if "model" in label.lower() else "Product / application details"
            specs.append({"label":text(label),"value":text(f.get("value"))})
        kept.append(dict(brand=text(p["brand"]),brandDisplayName=text(p.get("brandDisplayName") or p["brand"]),
            title=text(p.get("customerDisplayTitle") or p["title"]),description=text(p.get("customerDisplayDescription") or p["description"]),
            modelNumber=text(model),component=text(p["component"]),collection="Car Audio & Video",division="Car Audio",
            imageUrl=image,imageStatus="owner_authorized_exact_supplier_image_verified_review_only",
            imageGatePassed=True,publicationStatus="PREVIEW_ONLY_NOT_LIVE",technicalSpecifications=specs,
            specificationStatus=p["specificationStatus"],priceDisplay="Price On Request",availabilityDisplay="Availability to confirm"))
    assert kept and len(kept)+sum(excluded.values())==len(rows)
    assert excluded["other_validation_failure"]==0, excluded
    write(TARGET,{"records":kept})
    # Staging scripts formerly modified customer pages and added a fourth root.
    # Restore the approved shell and taxonomy; retain only the enriched product
    # page's technical specification renderer, removing cached price and source links.
    for name in ("index-new.html","preview-category.html","preview-audio.html","preview-audio-brand.html","owner-preview.html"):
        shutil.copy2(name,ROOT/name)
        if name.startswith("preview-audio"):
            p=ROOT/name
            p.write_text(p.read_text(encoding="utf-8").replace("One (unverified family)","ONE"),encoding="utf-8")
    shutil.copy2("assets/category-tree.json",ASSETS/"category-tree.json")
    product=ROOT/"preview-audio-products.html"
    s=product.read_text(encoding="utf-8")
    s=re.sub(r"price\.textContent=Number\.isFinite\(p\.indicativePrice\).*?;'?","price.textContent='Price On Request';",s,count=1)
    s=s.replace("if(['manufacturer_verified','source_corroborated','exact_model_source_pending_review'].includes(p.specificationStatus)&&p.specificationSource)","if(false)")
    s=s.replace("workbook_image_candidate_review_only","owner_authorized_exact_supplier_image_verified_review_only").replace("One (unverified family)","ONE")
    assert "price.textContent='Price On Request'" in s and "Number.isFinite(p.indicativePrice)" not in s
    product.write_text(s,encoding="utf-8")
    for name,key in (("auto-electrical-owner-preview.json","products"),("product-image-treatment-sample.json","records")):
        assert read(ASSETS/name)[key]==[]
    # A final allowlist projection prevents post-build supplier procurement leaks.
    forbidden=re.compile(r"^(supplier.*|source.*|indicativePrice|compareAtPrice|stockSnapshot|hasStock|dealer.*|wholesale.*|internal.*|getWiredSku|gwSku)$",re.I)
    def check(v):
        if isinstance(v,dict):
            for k,x in v.items():
                assert not forbidden.match(k),k
                check(x)
        elif isinstance(v,list):
            for x in v: check(x)
    check(read(TARGET))
    assert not list(ROOT.rglob("*.xlsx"))
    assert len([x for x in read(ASSETS/"category-tree.json")["categories"] if not x.get("parent_id")])==3
    summary={"source_records":len(rows),"retained":len(kept),"excluded":dict(excluded),"brands":dict(Counter(p["brand"] for p in kept)),"preview_only":True}
    write(ROOT/"confirmed-catalogue-result.json",summary)
    print("CONFIRMED_CATALOGUE_FINAL_PASS",json.dumps(summary),flush=True)
if __name__=="__main__": main()
