"""Bounded DOCX text extraction; logical blocks are not rendered Word pages."""
import io,zipfile
from defusedxml.ElementTree import fromstring

def reference_unit(name):
    suffix=name.lower().rsplit('.',1)[-1]
    return 'PDF pages' if suffix=='pdf' else 'images' if suffix in ('png','jpg','jpeg') else 'logical text blocks (not rendered pages)'

def docx_text(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        records=archive.infolist()
        if len(records)>2000 or len({i.filename for i in records})!=len(records):raise ValueError('DOCX contains excessive or duplicate entries')
        if sum(i.file_size for i in records)>30*1024*1024:raise ValueError('Expanded DOCX exceeds 30 MB')
        if 'word/document.xml' not in archive.namelist():raise ValueError('Not a supported Word DOCX document')
        parts=['word/document.xml']+sorted(i.filename for i in records if i.filename.startswith(('word/header','word/footer','word/footnotes','word/endnotes')) and i.filename.endswith('.xml'))
        blocks=[]
        ns='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
        for name in parts:
            root=fromstring(archive.read(name),forbid_dtd=True)
            lines=[]
            for paragraph in root.iter(ns+'p'):
                line=''.join((e.text or '') if e.tag in (ns+'t',ns+'delText') else ('\t' if e.tag==ns+'tab' else '\n' if e.tag in (ns+'br',ns+'cr') else '') for e in paragraph.iter())
                if line.strip():lines.append(line)
            if lines:blocks.append(name+'\n'+'\n'.join(lines))
        if not blocks:raise ValueError('DOCX has no readable text; upload a rendered PDF for scan review')
        return ['UNPAGINATED WORD TRANSCRIPT. References identify this text block, not a physical Word page. Tracked changes may include deleted text. Inspect the original; drawings, comments and embedded objects are not extracted.\n\n'+'\n\n'.join(blocks)]
