"""Recover the accepted catalogue photo register without relying on expired CI artifacts.
Revalidate source workbook images and digest-pinned historical candidate URLs.
Never approve a new or changed candidate merely because an image can be downloaded.
"""
import concurrent.futures, json, io, zipfile, collections
from pathlib import Path
from openpyxl import load_workbook
import importlib.util
spec=importlib.util.spec_from_file_location("audit",Path(__file__).with_name("audit-planetworld-batch.py"))
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
history=json.loads(Path("catalogue-review/planetworld-retained-photo-log-evidence.json").read_text())
initial={r["gwa"]:r for r in history["initial"]}
changes={r["gwa"]:r for r in history["changes"]}
repaired=set(history["repaired"])
blocked={m.casefold() for m in history["known_individual_exclusions"]}
blocked.update(m.casefold() for g in history["known_shared_groups"]+history["additional_known_shared_rejections"] for m in g)
# The targeted script could change these URLs. Without its retained final
# row or a later explicit exact-photo repair, do not reuse an earlier candidate.
targeted={"GWA-ALP-R2-W10D2","GWA-AUD-69030021","GWA-FOC-IW-IMP22-IMPULSE","GWA-HRZ-78242015","GWA-ONE-3E2040F","GWA-ONE-CAM007-AHD","GWA-ONE-ON017-2A11","GWA-ONE-ON4989-X","GWA-ONE-OX-4990DVR","GWA-ONE-OX-4991DVR","GWA-ONE-OX-CPAA3","GWA-ONE-OX-LCAM001"}
rows=[]
with zipfile.ZipFile(audit.ARCHIVE) as archive:
    assert len(archive.namelist())==11
    for name in archive.namelist():
        book=load_workbook(io.BytesIO(archive.read(name)),read_only=True,data_only=True)
        it=iter(book["Store_Catalog_Upload"].values);header=next(it)
        for i,values in enumerate(it,2):
            d=dict(zip(header,values))
            assert str(d["Publish Status"]).strip().casefold()=="active"
            rows.append(dict(workbook=name,row=i,sku=str(d["Supplier SKU Reference"]).strip(),gwa=str(d["Get Wired Auto SKU"]).strip(),brand=str(d["Vendor / Brand"]).strip(),title=str(d["Product Title"]).strip(),category=d["Product Category"],image=d["Product Image URL"]))
        book.close()
assert len(rows)==521 and len({r["gwa"] for r in rows})==521
def recover(r):
    key=r["gwa"]; prior=changes.get(key,initial.get(key))
    def hold(reason):
        return dict(r,status="UNRESOLVED",resolved="",digest="",reason=reason)
    if r["sku"].casefold() in blocked:return hold("Owner exclusion register")
    if key in repaired:return hold("Restore from separately reviewed exact-model override")
    if prior:
        assert all(r[k]==prior[k] for k in ("sku","gwa","brand","title","image","workbook","row")),key
        if prior.get("status") not in ("REPLACEMENT_CANDIDATE","REPLACEMENT_APPROVED"):return hold("Historical exception without accepted image")
        if key in targeted and key not in changes and prior["status"]!="REPLACEMENT_APPROVED":return hold("Final targeted evidence unavailable")
        # The 29 Nov final QA recorded all models other than the explicit
        # exclusions as accepted; reuse only unchanged historical candidate bytes.
        try:
            url,digest=audit.verified_image(prior.get("resolved"))
            if digest!=prior.get("digest"):return hold("Historical image digest changed")
            return dict(r,status="REPLACEMENT_APPROVED",resolved=url,digest=digest,source=prior.get("source"),approvalBasis="Historical accepted model plus unchanged retained photo digest")
        except Exception as e:return hold("Historical photo unavailable: "+type(e).__name__)
    try:
        url,digest=audit.verified_image(r["image"])
        return dict(r,status="ORIGINAL_AVAILABLE",resolved=url,digest=digest,source="Workbook")
    except Exception as e:return hold("Original photo unavailable: "+type(e).__name__)
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
    result=list(pool.map(recover,rows))
Path("/tmp/planetworld-batch-image-evidence.json").write_text(json.dumps(result,indent=2))
print("RECOVERED_PHOTO_EVIDENCE",dict(collections.Counter(x["status"] for x in result)),flush=True)
print("RECOVERY_WITHHELD",json.dumps([{"gwa":x["gwa"],"reason":x.get("reason")} for x in result if x["status"]=="UNRESOLVED"]),flush=True)

