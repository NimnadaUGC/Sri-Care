# Sri-Care final report

Final academic report dated 14 December 2026. Formatting follows Assignment_03/Assignment_SB_Final.docx: centred University of Ruhuna crest and cover, Times New Roman typography, page setup, right-aligned header and footer. Both members appear in separate centred blocks, one below the other, with their index numbers. Navy table headers, restrained navy chapter headings and the existing diagram colours preserve the report’s visual identity. The cover is unnumbered; body numbering begins at Page 1. Version labels occur only in filenames and supporting folder names, not inside the report.

## Deliverables

- `CSC4222_Assignment_04_Sri_Care_Report_v2.pdf`: 24-page submission PDF.
- `CSC4222_Assignment_04_Sri_Care_Report_v2.docx`: editable Word report.
- `figures/`: seven redrawn diagrams in editable SVG and high-resolution PNG formats.
- `screenshots/`: current desktop and mobile captures using synthetic demo data.
- `assets/ruhuna-crest.png`: crest from the Assignment 3 reference document.
- `source/`: report content, Word builder, diagram builder and verified pagination map.

The original report remains available in the parent Documentation directory. The report identifies application revision `add2f9090ca6569d13f61220710e357135e53e9b`. Report publication may be in a later Git commit.

## Rebuild

Requires Python with python-docx and Pillow, plus rsvg-convert for diagram rasterisation. Arial is used in diagrams; Times New Roman is used in the report, following the final Assignment 3 reference. Run:

```sh
python3 source/build_diagrams.py
python3 source/build_report.py
```

Export the resulting DOCX through LibreOffice or Word, then verify all pages, captions and contents-page numbers. `source/pagination.json` records the checked 24-page layout; update it if content changes pagination. The Codex bundled document renderer generated and checked this PDF. The source builder creates Word; the checked PDF is delivered separately.

## Evidence boundaries

The 12 passing Compose tests (29.06 seconds) and 12 passing Kubernetes tests (32.62 seconds) are historical development evidence from 27 November. They are not a new integration run. Recovery/scaling observations remain labelled as development records. Current evidence covers the production frontend build and reviewed customer interfaces; screenshots are not proof of new successful payment/provisioning transactions.

No new outage or throughput measurements are invented. The screencast and source archive remain separate submission deliverables. No generated credentials or local database files belong in the submission package.
