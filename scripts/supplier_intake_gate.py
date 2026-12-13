#!/usr/bin/env python3
"""Fail-closed supplier ZIP intake. A structural pass is NOT visual/identity approval."""
import argparse, collections, csv, hashlib, io, json, posixpath, re, sys, zipfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET
from PIL import Image

def check_photo(im,sku,errors,warnings):
    """Check the file only. Human review of this exact digest is still required."""
    rgba=im.convert('RGBA')
    alpha=rgba.getchannel('A')
    lo,hi=alpha.getextrema()
    if hi!=255:
        errors.append(sku+': no opaque product')
        return
    if lo==255:
        # Permit white paper, including light JPEG noise around the edges.
        rgb=im.convert('RGB')
        w,h=rgb.size
        border=[rgb.getpixel((x,y)) for x in range(w) for y in (0,h-1)]
        border.extend(rgb.getpixel((x,y)) for y in range(h) for x in (0,w-1))
        if sum(min(px)>=240 for px in border)<.97*len(border):
            errors.append(sku+': opaque background needs a clean white margin')
            return
        mask=rgb.convert('L').point(lambda v: 255 if v<235 else 0)
        box=mask.getbbox()
        if not box or mask.histogram()[255]<100:
            errors.append(sku+': empty or indistinct white image')
            return
    elif lo==0:
        box=alpha.getbbox()
    else:
        errors.append(sku+': partial background opacity')
        return
    if 0 in box[:2] or box[2]==im.width or box[3]==im.height:
        warnings.append(sku+': inspect edge contact and complete product')


MAX_ZIP=24_000_000
MAX_EXPANDED=200_000_000
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
REL='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
REQUIRED={'get wired sku','supplier sku','brand','product name','product description','product application',
          'main category','subcategory','source page number','image filename','image verification status',
          'price status','stock status','overall qa status'}
VISUAL_FIELDS=('exact_product_verified','no_retail_packaging','commercial_image_quality',
               'complete_product','source_text_verified','safety_ratings_verified','accessory_disclosure_verified',
               'no_supplier_text_or_watermark','no_price_or_catalogue_graphics',
               'product_markings_preserved','clean_edges_and_readable_detail')
SHEETS={'Approved Products','Excluded Products','Image Verification','Duplicate Analysis','Category Mapping','QA Summary'}
def sha(b):return hashlib.sha256(b).hexdigest()
def normalized(v):return ' '.join(str(v or '').strip().split()).casefold()
def valid_path(n):
    p=PurePosixPath(n)
    return bool(n) and not p.is_absolute() and '..' not in p.parts and '\\' not in n and ':' not in n and not n.startswith('/')
def safe_archive(z):
    names=[x.filename for x in z.infolist()]
    if any(not valid_path(n) for n in names) or len({n.casefold() for n in names})!=len(names):raise ValueError('Unsafe or duplicate archive paths')
    if len(names)>10000 or sum(x.file_size for x in z.infolist())>MAX_EXPANDED:raise ValueError('Expanded archive exceeds safe limits')
    if any((x.external_attr>>16)&0o170000==0o120000 or x.flag_bits&1 for x in z.infolist()):raise ValueError('Links or encrypted members are forbidden')
    if z.testzip() is not None:raise ValueError('ZIP CRC failure')
def workbook(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        safe_archive(z)
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            shared=[''.join(t.text or '' for t in s.findall('.//m:t',NS)) for s in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        rels={r.attrib['Id']:r.attrib['Target'] for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        result={}
        for sheet in ET.fromstring(z.read('xl/workbook.xml')).findall('m:sheets/m:sheet',NS):
            target=rels[sheet.attrib[REL]]
            path=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
            if not path.startswith('xl/worksheets/') or not valid_path(path):raise ValueError('Invalid sheet relationship')
            rows=[]
            for row in ET.fromstring(z.read(path)).findall('.//m:sheetData/m:row',NS):
                cells={}
                for c in row.findall('m:c',NS):
                    col=re.match(r'^[A-Z]+',c.attrib['r']).group()
                    typ=c.attrib.get('t');v=c.findtext('m:v',default='',namespaces=NS)
                    if typ=='s':v=shared[int(v)]
                    elif typ=='inlineStr':v=''.join(t.text or '' for t in c.findall('.//m:t',NS))
                    elif typ=='e':raise ValueError('Workbook contains an Excel error')
                    if c.find('m:f',NS) is not None:raise ValueError('Import worksheets must contain literal verified values, not formulas')
                    cells[col]=v
                if any(str(v).strip() for v in cells.values()):rows.append(cells)
            if not rows:result[sheet.attrib['name']]=([],[]);continue
            cols={k:normalized(v) for k,v in rows[0].items() if normalized(v)}
            if len(set(cols.values()))!=len(cols):raise ValueError('Duplicate workbook headers')
            result[sheet.attrib['name']]=(list(cols.values()),[{name:row.get(k,'') for k,name in cols.items()} for row in rows[1:]])
        return result
def audit(path,review_path=None):
    report={'file':Path(path).name,'errors':[],'warnings':[],'records':0,'images':0,'status':'REJECTED'}
    errors=report['errors'];warnings=report['warnings']
    try:
        raw=Path(path).read_bytes()
        report['sha256']=sha(raw);report['bytes']=len(raw)
        if len(raw)>=MAX_ZIP:errors.append('ZIP must be smaller than 24 MB target for browser upload')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            safe_archive(z)
            names=[n for n in z.namelist() if not n.endswith('/')]
            books=[n for n in names if n.lower().endswith('.xlsx')]
            if len(books)!=1:raise ValueError('Exactly one import workbook required')
            root=posixpath.dirname(books[0]);join=lambda n:posixpath.join(root,n) if root else n
            images={n:n for n in names if n.lower().endswith('.png')}
            report['images']=len(images)
            sheets=workbook(z.read(books[0]))
            missing=SHEETS-set(sheets)
            if missing:errors.append('Missing mandatory worksheets: '+', '.join(sorted(missing)))
            sheet='Approved Products' if 'Approved Products' in sheets else 'Store Upload'
            if sheet not in sheets:raise ValueError('No approved import sheet')
            cols,rows=sheets[sheet];report['records']=len(rows)
            missing=REQUIRED-set(cols)
            if missing:errors.append('Missing mandatory columns: '+', '.join(sorted(missing)))
            if not rows:errors.append('No approved product records')
            if len(rows)!=len(images):errors.append(f'Package contains {len(rows)} product rows but {len(images)} PNGs; each ZIP must contain only its matching images and rows')
            seen=set();supplier=set();mpn=set();used=set();image_sha={};bindings={};shared=set()
            for row in rows:
                sku=str(row.get('get wired sku','')).strip();sid=normalized(row.get('supplier sku'));brand=normalized(row.get('brand'));part=normalized(row.get('manufacturer part number'))
                if not sku or not re.fullmatch(r'[A-Za-z0-9-]{3,40}',sku):errors.append('Invalid Get Wired SKU: '+sku)
                key=sku.casefold()
                if key in seen:errors.append('Duplicate Get Wired SKU: '+sku)
                seen.add(key)
                if not sid:errors.append(sku+': missing supplier SKU')
                elif sid in supplier:errors.append(sku+': duplicate supplier SKU')
                supplier.add(sid)
                if brand and part:
                    if (brand,part) in mpn:errors.append(sku+': duplicate brand/manufacturer part number needs variant review')
                    mpn.add((brand,part))
                for f in ('product name','product description','product application','main category','subcategory','source page number','price status','stock status'):
                    if f in cols and not normalized(row.get(f)):errors.append(sku+': missing '+f)
                product=' '.join(str(row.get(k,'')) for k in ('product name','product description','technical specifications','specifications'))
                if re.search(r'\b(?:xxxx\s*(?:kg|lb)?|tbd|unreadable|unknown rating)\b',product,re.I):errors.append(sku+': unresolved placeholder or rating')
                if normalized(row.get('overall qa status')) not in {'approved','passed','pass'}:errors.append(sku+': not explicitly approved')
                if normalized(row.get('image verification status')) not in {'approved','passed','pass','verified'}:errors.append(sku+': image review not approved')
                ref=str(row.get('image filename') or row.get('image path') or '').strip().replace('\\','/')
                if not valid_path(ref):errors.append(sku+': invalid image reference');continue
                candidates=[join(ref),join('images/'+ref),join('Images/'+ref),ref]
                matches=list(dict.fromkeys(n for n in candidates if n in images))
                if len(matches)!=1:errors.append(sku+': missing or ambiguous exact image '+ref);continue
                n=matches[0]
                if n in used:errors.append(sku+': image reference reused')
                used.add(n)
                b=z.read(n);digest=sha(b);bindings[sku]={'filename':n,'sha256':digest,'description':str(row.get('product description',''))}
                if digest in image_sha:
                    shared.update((sku,image_sha[digest]));warnings.append(sku+': shared image requires original-source variant verification')
                image_sha[digest]=sku
                try:
                    with Image.open(io.BytesIO(b)) as im:
                        im.load()
                        if im.format!='PNG' or im.size!=(800,800):errors.append(sku+': expected actual 800x800 PNG')
                        check_photo(im,sku,errors,warnings)
                except Exception:errors.append(sku+': image cannot be decoded')
            if set(images)-used:errors.append(f'{len(set(images)-used)} unreferenced product images')
            for n in ('QA_Report.txt','manifest.csv'):
                if join(n) not in names:errors.append('Missing '+n)
            if join('manifest.csv') in names:
                records=list(csv.DictReader(io.StringIO(z.read(join('manifest.csv')).decode('utf-8-sig'))))
                actual={v['filename']:v['sha256'] for v in bindings.values()}
                declared={}
                for item in records:
                    n=str(item.get('filename',''));d=str(item.get('sha256','')).lower()
                    n=join(n) if n not in actual else n
                    if n in declared:errors.append('Duplicate manifest filename: '+n)
                    declared[n]=d
                if declared!=actual:errors.append('Manifest must enumerate exactly the referenced PNG filenames and SHA256 digests')
            report['matched_images']=len(used)
            report['unmatched_rows']=len(rows)-len(bindings)
        if not errors:
            report['status']='STRUCTURAL_PASS_VISUAL_REVIEW_REQUIRED'
            warnings.append('Structure cannot prove exact model, packaging removal, halos, sharpness or safety-critical ratings. Independently inspect each image and original source.')
            if review_path:
                review=json.loads(Path(review_path).read_text())
                if review.get('package_sha256')!=report['sha256'] or not str(review.get('reviewer','')).strip():errors.append('Independent review not tied to this exact package or reviewer missing')
                reviewed=review.get('products',{})
                if set(reviewed)!=set(bindings):errors.append('Independent review must cover exactly every approved SKU')
                for sku,data in bindings.items():
                    v=reviewed.get(sku,{})
                    if v.get('image_sha256')!=data['sha256'] or not all(v.get(k) is True for k in VISUAL_FIELDS):errors.append(sku+': independent product-only/source/visual approval incomplete')
                    if sku in shared and v.get('shared_image_variant_verified') is not True:errors.append(sku+': shared image not verified against original source')
                    if v.get('accessories_not_included') is True and 'accessories pictured are not included' not in normalized(data['description']):errors.append(sku+': required accessory exclusion notice missing')
                if not errors:report['status']='INDEPENDENT_REVIEW_ATTESTED'
        if errors:report['status']='REJECTED'
    except Exception as e:
        errors.append(type(e).__name__+': '+str(e));report['status']='REJECTED'
    return report
def main():
    p=argparse.ArgumentParser();p.add_argument('zip');p.add_argument('--independent-review');p.add_argument('--json-output');a=p.parse_args()
    result=audit(a.zip,a.independent_review)
    out=json.dumps(result,indent=2,ensure_ascii=False)
    if a.json_output:Path(a.json_output).write_text(out+'\n')
    print(out)
    # Never grant import acceptance solely on automated checks.
    return 0 if result['status']=='INDEPENDENT_REVIEW_ATTESTED' else 2 if result['status']=='STRUCTURAL_PASS_VISUAL_REVIEW_REQUIRED' else 1
if __name__=='__main__':sys.exit(main())
