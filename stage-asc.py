"""Run on the preview branch: python stage-asc.py MAIN_CHECKOUT PRIVATE_OUTPUT.
Requires Pillow and openpyxl. Output is private reconciliation input, never a web root.
"""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from zipfile import ZipFile
from tempfile import TemporaryDirectory
from io import BytesIO
import json,re,sys,unicodedata
from PIL import Image
from openpyxl import load_workbook

PINS=[["ASC_4x4_Outdoor_Final_Import_Part1.zip","b572c0fb02e212769666ce706afa3a6669f1113b8291d528d0d4a0e384657c30",62,0],["ASC_4x4_Outdoor_Final_Import_Part2.zip","90f8e26d6605a5d81bf7d863b553b6d6b30cce104419bf8f142133f1d3b64138",85,1],["ASC_4x4_Outdoor_Final_Import_Part3.zip","799bff69cb1cb3d9b83c1073130129683a0dd76eb114e367d01b1f944cdb3e93",70,1],["ASC_4x4_Outdoor_Final_Import_Part4.zip","2485b3bfd5a99ad479eb3a376f91f077d9d70662eeeffc3072562564e991662f",17,1],["ASC_Camping_Final_Import_Part1.zip","8ef6a7b0839e6a4279929a97e0d9ccf24aab65027eb9cde6ae92277a9acadd56",22,0],["ASC_Covers_Final_Import_Part1.zip","b4736203824e824501580cf50c5d66660c01966e74ab94411266eca2a4dae679",57,0],["ASC_Covers_Final_Import_Part2.zip","aac77db6a6ee83372af994a48158df7ae304a79c2b0389477db1c4e69b68176c",46,0],["ASC_Marine_Vol6_Boat_Fittings_Electrical_Part1.zip","f2ac9bec09af4e424d6d5b757b138c48cd6dfbf665fde662e2ddf97a5559bc10",32,0],["ASC_Marine_Vol6_Boat_Fittings_Part2.zip","16efe544479cb37cd80ec6c067756ca4190114498d65001fc6a3a7faef5b1a57",23,0],["ASC_Marine_Vol6_Cabin_Lighting_Part1.zip","4810eeca55e875e718468b7fabc01cb529a994c4bc858159b567da181322ac63",8,0],["ASC_Marine_Vol6_Consumables_Part1.zip","40e56237d5fe5383e01561f3fa509d6b41adf1345fbc536097528b567a166f99",83,0],["ASC_Marine_Vol6_Electrical_Accessories_Part1.zip","b4f6857342a5fecda322f3044205f937b86cbea435e70540b557286c469af199",3,1],["ASC_Marine_Vol6_Fishing_Accessories_Part1.zip","8cf58c1005437237a41863cd299a738571e9c73de8debc79bb58992c0cc29e7b",6,0],["ASC_Marine_Vol6_Fuel_System_Accessories_Part1.zip","b807cdd49dc9b4936933c53955116cf732acdba8ee40ddc84396ec10a0cec38f",41,0],["ASC_Marine_Vol6_Gaskets_Part1.zip","6bffddd380dd82b8110fdce625b7e48008393a75d98dcae246182c3f0018e5e2",65,0],["ASC_Marine_Vol6_Gaskets_Part2.zip","06b6b083525ac48db4357f4fb070d7bafc53abeec9c4e65d14c0138d2b6943d3",32,0],["ASC_Marine_Vol6_Gaskets_Part3.zip","985ff67bc03f7e82ad19a7bad4f266236f3809ac88e1f53cd4ce0db92e1d9376",36,0],["ASC_Marine_Vol6_Gaskets_Part4.zip","d549250cb6df27d75c4f36244752682dc03abfddd92f3d92a1275186d659ccbc",27,0],["ASC_Marine_Vol6_Gearbox_Part1.zip","3f08208f46186c83e1ce27e898b560c2e4f232cb1b72f509ba3597956a085960",6,0],["ASC_Marine_Vol6_Gearbox_Part2.zip","a59b4fb8fe81c77b1a584c7ea5679eedc8e8e7dae5aecadd5f42596f23ccf7d4",20,0],["ASC_Marine_Vol6_Gearbox_Part3.zip","36b0347011b2a57d6d05127a2c3cb20e6a9e3833e3e7c25c0b192cced97730cd",16,0],["ASC_Marine_Vol6_Gearbox_Part4.zip","9bd23d10a4f38638eb387fa6abd83ef8f1af8ac59e493cab4ad08b44666eeacd",23,0],["ASC_Marine_Vol6_Gearbox_Propellers_Part1.zip","a09c070a6b6d5cf1bc7c4dec8c914531f9e212377cd53034b094b366831ca502",40,0],["ASC_Marine_Vol6_Hoses_Clamps_Fittings_Part1.zip","0b6daaa0db1427ba90ddab926adc475a6501b2ee002e7784ef4bdead3fd3a950",64,0],["ASC_Marine_Vol6_Impellers_Steering_Part1.zip","9f203ad2f9888e957e3e6a85b99787dbba19c97b5c7bd4020e3f446275ecc498",19,0],["ASC_Marine_Vol6_Marine_Audio_Part1.zip","5d852c86a7e574a1faca8e25a4b0a194ae2c33cb10d5dd8f677a77621985bcf0",11,0],["ASC_Marine_Vol6_Marine_Instruments_Part1.zip","b5af0c96be99b58cabff440c8913faf95a88250e3621a006bb3bd991e9b5b8a9",46,0],["ASC_Marine_Vol6_Midsection_Part1.zip","b95ffb75af792fbb779affd2c004c0bf43c63affdb98db2b78e3a8d3a0ec9077",24,0],["ASC_Marine_Vol6_Offroad_Lighting_4x4_Part1.zip","892b2c34ea88623a98f546a7b5e66f4d516b990907ad15bb12d5061faa7c9392",36,2],["ASC_Marine_Vol6_Outdoor_Lighting_Camping_Part1.zip","41929dc83f926d68c087ff2125117e3800aead57bab187bd6dbb1adaa60432f6",38,1],["ASC_Marine_Vol6_Powerhead_Part1.zip","35c950261881cdf710504432de9ed2a8aa5bbcee541159b1bed5b697fbaa071a",79,0],["ASC_Marine_Vol6_Powerhead_Part2.zip","7460cd2837d51c786daedabb05add4f1e107c227ca80f476b421b35083b4323c",32,0],["ASC_Marine_Vol6_Ropes_Boat_Accessories_Part1.zip","f561c6b7f5ee360a0e5641b6d74d367ce74514c903bead627f1e7a56f4593e2b",23,0],["ASC_Marine_Vol6_Steering_Part1.zip","83080cf9cbbee5c7a20746267645e2aec661d8247397b38c16285de3f6bc1edc",13,0],["ASC_Marine_Vol6_Steering_Part2.zip","84e60f71d76546b0cb4bcc9edb7e43db6f6330e9a4ec842325be9554816f0a9e",31,0],["ASC_Marine_Vol6_Trailer_Accessories_Part1.zip","2e3462dd3d74e33a78167413cb7d249d2c0db9bfaf7a730a976a61d839cf71c2",61,2],["ASC_October_1003_Final_Import.zip","744d7de728fe742710fc2a65332c793b0321ace1e06916d8387f3e0e9c8c5624",7,0],["ASC_Rigging_Final_Import_Part1.zip","e12669916f62ca04f2d141eaf65d38aa2e23e8149137c2b1868f6d27fb157e14",49,0],["ASC_Seaflo_Final_Import_Part1.zip","df75016ab0c733b704e716eedd86ab1a64242612940c67c7c3d5aaf043b6c9a6",58,0]]
HOLDS={"GW4X-131":"FJ-HR","GW4X-510":"ATV-L","GW4X-445":"CARGO","GWV6-196-E072":"CB-RC","GWV6-341-L077":"FJ-HR","GWV6-341-L078":"FJ-SM","GWV6-357-O071":"ATV-L","GWV6-383-T139":"GNC","GWV6-396-T237":"CARGO"}
def check(ok,detail):
    if not ok:
        raise ValueError(detail)

def clean(x):
    return ' '.join(str(x if x is not None else '').split())

def key(x):
    return unicodedata.normalize('NFKC',clean(x)).casefold()

def route(category,sub):
    aliases={'auto electrical':'Auto Electrical Spares','trailer & towing':'Trailer & Towing',
             'towing & trailer':'Trailer & Towing','camping and outdoors':'Camping & Outdoors'}
    category=aliases.get(key(category),category)
    for leaf,department in [('Seat Covers','Vehicle Accessories'),('Steering Wheel Covers','Vehicle Accessories'),
                            ('Thermostats','Engine Spares'),('Thermostat Housings','Engine Spares'),
                            ('Gas Pressure Regulators','Camping & Outdoors'),('Gas & Pressure Regulators','Camping & Outdoors')]:
        if key(sub)==key(leaf):
            return department,leaf
    return category,sub

def read_package(path,pin):
    name,digest,count,held=pin
    check(sha256(path.read_bytes()).hexdigest()==digest,name)
    with ZipFile(path) as z:
        names=z.namelist()
        books=[n for n in names if n.lower().endswith('.xlsx')]
        check(len(books)==1 and len(names)==len(set(names)) and z.testzip() is None,name)
        wb=load_workbook(BytesIO(z.read(books[0])),read_only=True,data_only=True)
        data=iter(wb['Approved Products'].values)
        headers=list(map(clean,next(data)))
        used=set()
        for values in data:
            if not any(values):
                continue
            d=dict(zip(headers,values))
            sku,code,title,desc,cat,sub,img=[clean(d[k]) for k in
                ('Get Wired SKU','Supplier SKU','Product Name','Product Description','Main Category','Subcategory','Image Filename')]
            check(all([code,title,desc,cat,sub,img]) and re.fullmatch('[A-Z0-9-]+',sku),sku)
            check(key(d['Overall QA Status'])=='approved' and key(d['Image Verification Status'])=='verified',sku)
            check(img in names and img not in used and Path(img).stem==sku,sku)
            used.add(img)
            raw=z.read(img)
            with Image.open(BytesIO(raw)) as im:
                im.load()
                check(im.size==(800,800) and im.format=='PNG',sku)
            price=d.get('Selling Price (ZAR)')
            check((price is None and key(d['Price Status'])=='price on request') or
                  (type(price) in (float,int) and price>0 and round(price,2)==price),sku)
            cat,sub=route(cat,sub)
            ref='GWRIG26-'+sku[5:] if name.startswith('ASC_Rigging_') and sku.startswith('GWRG-') else sku
            yield dict(source=name,original=sku,reference=ref,code=code,title=title,description=desc,
                       category=cat,subcategory=sub,price_cents=None if price is None else round(price*100),
                       confirmation_required=True,warranty='Product specific warranty',
                       image_sha256=sha256(raw).hexdigest()),raw
        wb.close()
        check(len(used)==count and used=={n for n in names if n.lower().endswith('.png')},name)

def build(main,dest,base):
    mapping=json.loads((base/'reviewed-catalogue-transfer/identity-map.json').read_text())
    prices=json.loads((base/'festive-opening-deals.json').read_text())['prices']
    check(len(mapping)==len(set(mapping.values()))==3726 and len(prices)==249 and
          set(prices)<=set(mapping.values()),'baseline or promotions changed')
    check(not dest.exists(),'choose a fresh private directory')
    existing={key(x) for x in mapping}
    records=[]; held=[]; seen=set()
    with TemporaryDirectory(dir=dest.parent) as tmp:
        stage=Path(tmp)/'stage'
        stage.mkdir()
        for pin in PINS:
            before=len(held)
            for row,raw in read_package(main/'suppliers'/'ASC'/pin[0],pin):
                sku=row['original']
                if sku in HOLDS:
                    check(HOLDS[sku]==row['code'],sku)
                    held.append(row)
                    continue
                ref=key(row['reference'])
                check(ref not in seen and ref not in existing,ref)
                seen.add(ref)
                records.append(row)
                (stage/(row['reference']+'.png')).write_bytes(raw)
            check(len(held)-before==pin[3],pin[0])
        check(len(records)==1402 and {r['original'] for r in held}==set(HOLDS),'counts')
        codes=Counter(key(r['code']) for r in records)
        for r in records:
            r['duplicate_in_batch']=codes[key(r['code'])]>1
        result=dict(preview_only=True,requires_baseline_supplier_code_join=True,
                    records=records,withheld=held)
        (stage/'private-reconciliation.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')
        stage.rename(dest)

if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]),Path(__file__).parent)
