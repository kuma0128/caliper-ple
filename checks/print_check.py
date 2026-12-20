"""Synthetic print tests for the PDF probe. No engineering data or network."""
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
import pymupdf as pdf
sys.path.insert(0,str(Path.cwd()))
import evidence

def write(path,mode,turn=0,count=1,width=480):
    with pdf.open() as doc:
        for i in range(count):
            p=doc.new_page(width=width,height=288)
            if mode=="blank" or (mode=="missing" and i==count-1):
                continue
            if mode=="linework":
                p.draw_line((15,15),(200,235),width=3)
                p.draw_rect((61,31,187,84),width=2)
            else:
                text="BAY-012000"
                value=width-19 if mode=="clipped" else 39
                p.insert_text((value,118),text,fontsize=16,render_mode=3 if mode=="invisible" else 0)
                if mode=="clipped":
                    p.insert_text((32,29),"UNIT LOG",fontsize=9)
            p.set_rotation(turn)
        doc.save(path)

def main():
    from collections import Counter
    score=Counter()
    with TemporaryDirectory(prefix="printcheck-") as td:
        root=Path(td)
        rng=random.Random(1339)
        for j in range(12):
            for case in ("clean","linework","blank","invisible","clipped","missing"):
                dest=root/(case+str(j)+".pdf")
                n=12 if case=="missing" else 1
                write(dest,case,(j%4)*90,n,width=rng.randrange(350,602))
                report=evidence.probe(dest)
                assert report["check"]==("structure" if case in ("clean","linework") else "inspect"),(case,j,report)
                if case in ("blank","invisible","missing"):
                    assert report["uniform_pages"]==[n],report
                if case=="clipped":assert report["possible_cut_text"]==[1]
                assert report["pages"]==n
                assert len(report["rendered"])==min(n,5)
                score[case]+=1
        doc=root/"book.pdf"
        write(doc,"clean",90,11)
        assert evidence.probe(doc)["check"]=="partial"
        assert evidence._pdf(doc,101*1024**2)["check"]=="partial"
        bad=root/"empty.pdf"
        bad.write_bytes(b"%PDF-1.4\n%%EOF\n")
        assert evidence.probe(bad)["check"]=="failed"
        bad.write_bytes(b"%PDF-1.4\n")
        assert evidence.probe(bad)["check"]=="failed"
    print("PASS",dict(score),"plus size, sampling and corrupt-file controls")

if __name__=="__main__":main()
