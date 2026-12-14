"""Isolated, time-bounded OCR worker. Output is a proposal, never evidence."""
import sys
import pymupdf

def extract(path, page, languages, models):
    with pymupdf.open(path) as original:
        p=original[page-1]
        if p.rect.width*p.rect.height>40000000:
            raise ValueError('Page dimensions exceed OCR limit')
        scale=min(180/72,(12000000/(p.rect.width*p.rect.height))**0.5)
        pix=p.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False)
        result=pix.pdfocr_tobytes(language=languages,tessdata=models)
    with pymupdf.open(stream=result,filetype='pdf') as parsed:
        return parsed[0].get_text()

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    print(extract(sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4]))
