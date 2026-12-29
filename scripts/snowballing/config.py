"""Paths used by the citation-search scripts. Override with environment variables if needed."""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PRISMA = os.environ.get('REVIEW_PRISMA', os.path.join(ROOT, 'data', 'PRISMA.xlsx'))   # screening record of the database search
PICO = os.environ.get('REVIEW_PICO', os.path.join(ROOT, 'data', 'PICO.xlsx'))         # data extraction of the included studies
WORK = os.environ.get('SNOW_WORK', os.path.join(ROOT, 'work', 'snowballing'))         # cache, intermediate files and PDFs (not versioned)
TXT = os.environ.get('SNOW_TXT', os.path.join(ROOT, 'work', 'papers_txt'))            # pdftotext output of the included reports, named <Study_ID>_*.txt
OCR = os.environ.get('SNOW_OCR', os.path.join(ROOT, 'work', 'papers_ocr'))            # OCR text of scanned reports, named <Study_ID>.txt (optional)
os.makedirs(WORK, exist_ok=True)
