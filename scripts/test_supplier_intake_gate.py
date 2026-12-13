import csv,hashlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from xml.sax.saxutils import escape
from PIL import Image,ImageDraw
from supplier_intake_gate import audit,VISUAL_FIELDS,SHEETS
def xlsx(rows):
    headers=['Get Wired SKU','Supplier SKU','Brand','Product Name','Product Description','Product Application','Main Category','Subcategory','Source Page Number','Image Filename','Image Verification Status','Price Status','Stock Status','Overall QA Status']
    names=['Approved Products']+sorted(SHEETS-{'Approved Products'})
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        z.writestr('xl/workbook.xml','<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'+''.join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i,n in enumerate(names,1))+'</sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels','<Relationships>'+''.join(f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1,len(names)+1))+'</Relationships>')
        for i,name in enumerate(names,1):
            data=[headers]+rows if name=='Approved Products' else [['Status'],['Fixture']]
            body=''.join('<row>'+''.join(f'<c r="{chr(65+j)}{k}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>' for j,v in enumerate(row))+'</row>' for k,row in enumerate(data,1))
            z.writestr(f'xl/worksheets/sheet{i}.xml','<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+body+'</sheetData></worksheet>')
    return out.getvalue()
class IntakeTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)/'catalogue.zip';self.review=Path(self.tmp.name)/'review.json'
        self.row=['GWX-001','S-1','Fixture','Part','Accurate fixture','Electrical connection','Auto Electrical Spares','Terminals','1','GWX-001.png','Passed','To be confirmed','To be confirmed','Approved']
    def tearDown(self):self.tmp.cleanup()
    def write(self,rows=None,opaque=False,wrong_size=False,unsafe=False,blank=False):
        image=Image.new('RGB' if opaque else 'RGBA',(400,400) if wrong_size else (800,800),'white' if opaque else (0,0,0,0))
        if not blank:ImageDraw.Draw(image).rectangle((50,50,300,300),fill='red')
        out=io.BytesIO();image.save(out,format='PNG');raw=out.getvalue();self.digest=hashlib.sha256(raw).hexdigest()
        with zipfile.ZipFile(self.p,'w') as z:
            z.writestr('Catalogue.xlsx',xlsx(rows if rows is not None else [self.row]))
            z.writestr('images/GWX-001.png',raw)
            z.writestr('QA_Report.txt','Fixture only')
            z.writestr('manifest.csv','filename,sha256\nimages/GWX-001.png,'+self.digest+'\n')
            if unsafe:z.writestr('../escape.txt','bad')
    def test_structural_never_auto_approves(self):
        self.write();r=audit(self.p);self.assertEqual(r['status'],'STRUCTURAL_PASS_VISUAL_REVIEW_REQUIRED',r)
    def test_independent_review_requires_product_only(self):
        self.write();review={'package_sha256':hashlib.sha256(self.p.read_bytes()).hexdigest(),'reviewer':'Test fixture','products':{'GWX-001':{'image_sha256':self.digest,**{x:True for x in VISUAL_FIELDS}}}}
        review['products']['GWX-001']['no_retail_packaging']=False;self.review.write_text(json.dumps(review));self.assertEqual(audit(self.p,self.review)['status'],'REJECTED')
        review['products']['GWX-001']['no_retail_packaging']=True;self.review.write_text(json.dumps(review));self.assertEqual(audit(self.p,self.review)['status'],'INDEPENDENT_REVIEW_ATTESTED')
        review['package_sha256']='wrong';self.review.write_text(json.dumps(review));self.assertEqual(audit(self.p,self.review)['status'],'REJECTED')
    def test_missing_and_duplicate_images(self):
        self.write([self.row,self.row]);r=audit(self.p);self.assertEqual(r['status'],'REJECTED');self.assertTrue(any('duplicate' in x.lower() for x in r['errors']))
    def test_accessory_disclosure(self):
        self.write();review={'package_sha256':hashlib.sha256(self.p.read_bytes()).hexdigest(),'reviewer':'Test fixture','products':{'GWX-001':{'image_sha256':self.digest,**{x:True for x in VISUAL_FIELDS},'accessories_not_included':True}}}
        self.review.write_text(json.dumps(review));self.assertEqual(audit(self.p,self.review)['status'],'REJECTED')
        self.row[4]+='. Accessories pictured are not included.';self.write();review['package_sha256']=hashlib.sha256(self.p.read_bytes()).hexdigest();self.review.write_text(json.dumps(review));self.assertEqual(audit(self.p,self.review)['status'],'INDEPENDENT_REVIEW_ATTESTED')
    def test_opaque_white_background_requires_visual_review(self):
        self.write(opaque=True);r=audit(self.p);self.assertEqual(r['status'],'STRUCTURAL_PASS_VISUAL_REVIEW_REQUIRED',r)
    def test_blank_photo(self):
        for opaque in (True,False):
            with self.subTest(opaque=opaque):
                self.write(opaque=opaque,blank=True)
                self.assertEqual(audit(self.p)['status'],'REJECTED')
    def test_wrong_size(self):
        self.write(wrong_size=True);self.assertEqual(audit(self.p)['status'],'REJECTED')
    def test_unsafe_path(self):
        self.write(unsafe=True);self.assertEqual(audit(self.p)['status'],'REJECTED')
if __name__=='__main__':unittest.main()
