"""Explicit review findings that survive upstream catalogue refreshes."""
NOTES={
 '973d60aa-105c-4a2f-94f1-7640f0b5d6a7': 'HISTORICAL EDITION WARNING: the archived 259-page CrPC PDF from this repealed-Act entry contains the former five-hundred-rupee maintenance ceiling in section 125 (PDF page 58) and is not an up-to-date consolidation. Use only for historical research after checking amendments and savings. Do not derive current maintenance amounts or interim-maintenance timing from this edition. The 60-day proviso is separately reproduced in Rajnesh v Neha, original PDF page 18; the successor BNSS section 144 text must be checked for the applicable proceeding.'
}

def note(source_id):return NOTES.get(source_id,'')
