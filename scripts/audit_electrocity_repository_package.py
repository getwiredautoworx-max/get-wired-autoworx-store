#!/usr/bin/env python3
"""Read-only structural audit of the checked-in Electrocity source and image ZIPs."""
import csv, hashlib, json, zipfile
from collections import Counter, defaultdict
from pathlib import Path
from PIL import Image
from io import BytesIO

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"suppliers/Electrocity/Auto Electrical Spares"
CSV_PATH=BASE/"Electrocity_Full_Catalogue_GitHub_Upload.csv"
DATA_ZIP=BASE/"Electrocity_Catalogue_Data_GitHub_Upload.zip"
IMAGE_ZIPS=[BASE/f"Electrocity_Images_Part_{i:02d}.zip" for i in range(1,7)]
OUT=ROOT/"electrocity-package-structural-audit.json"

def sha(b): return hashlib.sha256(b).hexdigest()
def main():
    report={"supplier":"Electrocity","status":"HOLD","csv":{},"archives":[],"image_reference_audit":{},"errors":[]}
    with CSV_PATH.open("r",encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    report["csv"]={"rows":len(rows),"columns":len(rows[0]) if rows else 0,"sha256":sha(CSV_PATH.read_bytes())}
    public=[r.get("public_sku","").strip() for r in rows]
    report["csv"]["unique_public_skus"]=len(set(public))
    report["csv"]["duplicate_public_skus"]=len(public)-len(set(public))
    report["csv"]["review_status"]=dict(Counter(r.get("review_status","") for r in rows))
    report["csv"]["image_asset_status"]=dict(Counter(r.get("image_asset_status","") for r in rows))
    image_index=defaultdict(list)
    for path in [DATA_ZIP,*IMAGE_ZIPS]:
        if not path.is_file():
            report["errors"].append("Missing archive: "+path.name); continue
        raw=path.read_bytes()
        item={"name":path.name,"bytes":len(raw),"sha256":sha(raw),"crc":"PASS","members":0,"image_members":0}
        try:
            with zipfile.ZipFile(path) as z:
                bad=z.testzip()
                if bad: raise ValueError("CRC failure at "+bad)
                members=[n for n in z.namelist() if not n.endswith("/")]
                item["members"]=len(members)
                item["image_members"]=sum(n.lower().endswith((".png",".jpg",".jpeg",".webp")) for n in members)
                for n in members:
                    if n.lower().endswith((".png",".jpg",".jpeg",".webp")):
                        image_index[Path(n).name.casefold()].append((path.name,n,z.read(n)))
        except Exception as e:
            item["crc"]="FAIL"; report["errors"].append(path.name+": "+str(e))
        report["archives"].append(item)
    matched=missing=ambiguous=0; verified=[]; bad_images=[]
    for r in rows:
        filename=(r.get("image_filename") or r.get("image_path") or "").strip().replace("\\","/")
        if not filename: missing+=1; continue
        hits=image_index.get(Path(filename).name.casefold(),[])
        if not hits: missing+=1; continue
        if len(hits)>1: ambiguous+=1; continue
        matched+=1
        source,member,data=hits[0]
        try:
            with Image.open(BytesIO(data)) as im:
                im.load()
                item={"sku":r.get("public_sku",""),"filename":member,"archive":source,"format":im.format,"width":im.width,"height":im.height,"mode":im.mode,"sha256":sha(data)}
                if im.size!=(800,800): item["warning"]="not 800x800"; bad_images.append(item)
                if im.mode not in ("RGBA","LA") and "transparency" not in im.info: item["warning"]="no transparency channel"; bad_images.append(item)
                verified.append(item)
        except Exception as e:
            bad_images.append({"sku":r.get("public_sku",""),"filename":member,"error":str(e)})
    report["image_reference_audit"]={"rows":len(rows),"unique_image_references_matched":matched,"missing":missing,"ambiguous_basename_matches":ambiguous,"decoded_images":len(verified),"image_warnings_or_errors":bad_images[:200]}
    report["status"]="STRUCTURAL_REVIEW_ONLY" if not report["errors"] else "REJECTED"
    OUT.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"csv_rows":len(rows),"archives":report["archives"],"image_reference_audit":report["image_reference_audit"]|{"image_warnings_or_errors_count":len(bad_images)},"errors":report["errors"]},indent=2))
    if report["errors"]: raise SystemExit(1)
if __name__=="__main__": main()
