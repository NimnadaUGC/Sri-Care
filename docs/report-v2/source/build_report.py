from pathlib import Path
import sys
import shutil
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.section import WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image
from report_content import PAGES

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'CSC4222_Assignment_04_Sri_Care_Report_v2.docx'
FIG=ROOT/'figures'
shutil.copyfile(ROOT/'screenshots/dashboard.jpg',FIG/'dashboard.jpg')
D=Document()
sec=D.sections[0]
sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=Inches(.75);sec.bottom_margin=Inches(.7)
sec.left_margin=sec.right_margin=Inches(.8)
sec.header_distance=Inches(.3);sec.footer_distance=Inches(.3)
sec.different_first_page_header_footer=False
for name in ['Normal','Body Text','Title','Subtitle','Heading 1','Heading 2','Heading 3','Caption']:
 s=D.styles[name];s.font.name='Times New Roman';s.font.color.rgb=RGBColor(0,0,0);s.font.italic=False
 s.paragraph_format.widow_control=True
D.styles['Normal'].font.size=Pt(11)
D.styles['Normal'].paragraph_format.line_spacing=1.1
D.styles['Normal'].paragraph_format.space_after=Pt(8)
for name,size,before,after in [('Title',32,0,12),('Subtitle',15,0,8),('Heading 1',16,10,7),('Heading 2',12.5,10,7),('Heading 3',11.5,10,7)]:
 s=D.styles[name];s.font.size=Pt(size);s.font.bold=name!='Subtitle';s.paragraph_format.space_before=Pt(before);s.paragraph_format.space_after=Pt(after)
 if name == 'Heading 1':s.font.color.rgb=RGBColor.from_string('24384D')
D.styles['Caption'].font.size=Pt(10)
D.styles['Caption'].font.italic=False
D.styles['Caption'].paragraph_format.space_after=Pt(9)
D.styles['Caption'].paragraph_format.space_before=Pt(3)
# Cover is an unnumbered section, as in Assignment_SB_Final.
D.core_properties.title='Sri Care Solution Documentation'
D.core_properties.subject='CSC 4222 Assignment 04 Sri Tel New Customer Experience'
D.core_properties.author='A.P.N.K. Abeysekara and A.S. Jayaranga'
D.core_properties.keywords='microservices, middleware, REST, publish subscribe, RabbitMQ, Docker, Kubernetes'


def p(text,style=None):
 para=D.add_paragraph(text,style);para.paragraph_format.widow_control=True;return para

def h(text):
 return D.add_paragraph(text,'Heading 2')

def page(title):
 para=D.add_paragraph(title,'Heading 1')
 # Each main chapter begins on a fresh page; its subsections flow together.
 fresh=title != 'Executive summary and contents'
 para.paragraph_format.page_break_before=fresh
 para.paragraph_format.keep_with_next=True
 return para

def table(headers,rows,widths=None):
 t=D.add_table(rows=1, cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
 if widths is None:
  widths=([1.8,3.75,1.45] if len(headers)==3 else [1.32,1.78,1.8,2.1])
  if headers[0]=='Topic or subscription':widths=[2.2,1.25,3.55]
  elif headers[0]=='Risk':widths=[1.8,2.9,2.3]
  elif headers[0]=='Delivery stage':widths=[1.55,2.85,2.6]
 widths=[w*6.9/sum(widths) for w in widths]
 for j,w in enumerate(widths):t.columns[j].width=Inches(w)
 for j,text in enumerate(headers):t.rows[0].cells[j].text=text
 for row in rows:
  c=t.add_row().cells
  for j,text in enumerate(row):c[j].text=str(text)
 for i,row in enumerate(t.rows):
  props=row._tr.get_or_add_trPr();cannot=OxmlElement('w:cantSplit');props.append(cannot)
  if i==0:
   repeat=OxmlElement('w:tblHeader');props.append(repeat)
  for j,c in enumerate(row.cells):
   c.width=Inches(widths[j]);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   pr=c._tc.get_or_add_tcPr()
   shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'24384D' if i==0 else ('F3F6F9' if i%2==0 else 'FFFFFF'));pr.append(shade)
   borders=OxmlElement('w:tcBorders')
   for side in ['top','left','bottom','right']:
    edge=OxmlElement('w:'+side);edge.set(qn('w:val'),'single');edge.set(qn('w:sz'),'4');edge.set(qn('w:color'),'D9D9D9');borders.append(edge)
   pr.append(borders)
   margins=OxmlElement('w:tcMar')
   for side,value in [('top',75),('bottom',75),('left',90),('right',90)]:
    m=OxmlElement('w:'+side);m.set(qn('w:w'),str(value));m.set(qn('w:type'),'dxa');margins.append(m)
   pr.append(margins)
   for para in c.paragraphs:
    para.paragraph_format.space_after=Pt(1);para.paragraph_format.space_before=Pt(0);para.paragraph_format.line_spacing=1.05
    if i==0:para.paragraph_format.keep_with_next=True
    if j==len(headers)-1 and len(headers)==3 and len(str(c.text))<22:para.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for run in para.runs:
     run.font.name='Times New Roman';run.font.size=Pt(10.5);run.font.color.rgb=RGBColor(255,255,255) if i==0 else RGBColor(0,0,0);run.font.bold=(i==0)
 p('').paragraph_format.space_after=Pt(1)
 return t

def fig(name,caption,maxwidth,maxheight):
 path=(ROOT/'screenshots' if name in ['services','notifications','checkout','account','help','bills','mobile-bills'] else FIG)/(name+('.jpg' if name in ['dashboard','services','notifications','checkout','account','help','bills','mobile-bills'] else '.png'))
 with Image.open(path) as im:w,he=im.size
 width=min(maxwidth,maxheight*w/he)
 para=p('');para.alignment=WD_ALIGN_PARAGRAPH.CENTER
 para.paragraph_format.space_after=Pt(0);para.paragraph_format.keep_with_next=True
 run=para.add_run();inline=run.add_picture(str(path),width=Inches(width))
 inline._inline.docPr.set('descr',caption)
 cap=p(caption,'Caption');cap.alignment=WD_ALIGN_PARAGRAPH.CENTER

def code(text):
 para=p('')
 para.paragraph_format.left_indent=Inches(.12)
 para.paragraph_format.space_before=Pt(3);para.paragraph_format.space_after=Pt(9)
 for i,line in enumerate(text.split('\n')):
  r=para.add_run(('\n' if i else '')+line);r.font.name='Courier New';r.font.size=Pt(9)

# Final Assignment 3 cover structure: two leading spaces, crest, course, title,
# members, department and date. Each member occupies a separate centred block.
for _ in range(2):
 para=p('');para.paragraph_format.space_after=Pt(19)
def centre(text,size=12,bold=False,italic=False,after=12,before=0):
 para=p(text);para.alignment=WD_ALIGN_PARAGRAPH.CENTER
 para.paragraph_format.space_before=Pt(before);para.paragraph_format.space_after=Pt(after)
 para.paragraph_format.line_spacing=1.1
 for run in para.runs:run.font.size=Pt(size);run.bold=bold;run.italic=italic
 return para
centre('UNIVERSITY OF RUHUNA',15,True,after=25)
para=p('');para.alignment=WD_ALIGN_PARAGRAPH.CENTER;para.paragraph_format.space_after=Pt(25)
para.add_run().add_picture(str(ROOT/'assets/ruhuna-crest.png'),height=Inches(1.5))
centre('CSC 4222',12,italic=True,after=12)
centre('Service Oriented Computing',25,after=12)
centre('Assignment 04',12,italic=True,after=12)
centre('Sri Tel New Customer Experience\nSri-Care',17,True,after=38)
centre('A.P.N.K. ABEYSEKARA\nSC/2021/12375',12,after=12)
centre('A.S. JAYARANGA\nSC/2021/12359',12,after=16)
centre('Department of Computer Science',12,after=7)
centre('Faculty of Science',12,after=7)
centre('14 December 2026',12,after=0,before=35)
# A new section gives the body the same independent Page 1 footer as Assignment 3.
body=D.add_section(WD_SECTION_START.NEW_PAGE)
body.header.is_linked_to_previous=False;body.footer.is_linked_to_previous=False
body.different_first_page_header_footer=False
num=OxmlElement('w:pgNumType');num.set(qn('w:start'),'1');body._sectPr.append(num)
header=body.header.paragraphs[0];header.alignment=WD_ALIGN_PARAGRAPH.RIGHT
run=header.add_run('CSC 4222  |  Assignment 04  |  Sri-Care');run.font.size=Pt(9.5)
footer=body.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
run=footer.add_run('Page ');run.font.size=Pt(9.5)
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)

page('Executive summary and contents')
p('Sri-Care addresses Sri Tel\u2019s customer-care scenario through a working web portal backed by five business services. We combine REST integration with durable publish/subscribe so payments and network requests have explicit confirmation states, while account notifications run independently. The local application uses separate service-owned databases and mock REST providers. Docker and Kubernetes validation each recorded twelve passing integration tests.')
p('This report explains the conceptual and implementation architectures, compares two alternatives, justifies the selected patterns and describes security, deployment, testing and known limits. It documents the implemented prototype; it does not claim production high availability, real card processing or completed native applications.')
h('Contents')
import json
pagination=json.loads((ROOT/'source/pagination.json').read_text()) if (ROOT/'source/pagination.json').exists() else {}
for idx,(title,_) in enumerate(PAGES):
 para=p('');para.paragraph_format.space_after=Pt(3)
 tabs=para.paragraph_format.tab_stops;tabs.add_tab_stop(Inches(6.75),WD_ALIGN_PARAGRAPH.RIGHT)
 para.add_run(title);para.add_run('\t'+str(pagination.get(title,idx+2)))
para=p('18 References and evidence catalogue\t'+str(pagination.get('18 References and evidence catalogue',20)));para.paragraph_format.space_after=Pt(6)
para.paragraph_format.tab_stops.add_tab_stop(Inches(6.75),WD_ALIGN_PARAGRAPH.RIGHT)

for title in ['Appendix A Final interface evidence','Appendix B Customer flow evidence','Appendix C API and event examples','Appendix D Reproducibility and evidence']:
 para=p(title+'\t'+str(pagination.get(title,'-')));para.paragraph_format.space_after=Pt(3);para.paragraph_format.tab_stops.add_tab_stop(Inches(6.75),WD_ALIGN_PARAGRAPH.RIGHT)
p('Diagram conventions','Heading 2')
p('Application revision: add2f9090ca6569d13f61220710e357135e53e9b. The seven redrawn technical figures use Arial labels, aligned components and straight or right-angle connectors. Editable SVG and high-resolution PNG exports accompany the diagram-generation source. Dashed components are proposed extensions. Each figure states any deliberately omitted routing detail. Screenshots were captured on 14 December 2026; earlier integration records retain their original dates.')

for title,blocks in PAGES:
 page(title)
 for block in blocks:
  kind=block[0]
  if kind=='p':p(block[1])
  elif kind=='h':h(block[1])
  elif kind=='table':table(block[1],block[2])
  elif kind=='fig':fig(*block[1:])
  elif kind=='code':code(block[1])
  elif kind=='steps':
   for i,text in enumerate(block[1],1):
    para=p(f'{i}. {text}');para.paragraph_format.space_after=Pt(6)

page('18 References and evidence catalogue')
p('External references support the technical concepts. Implementation claims are grounded in the delivered source and saved validation records. Original web-reference consultation date: 28 November 2026. This revision updates implementation evidence and presentation; it does not claim a new review of each external website. The assignment brief remains the authority for scope and evaluation.')
refs=[
('[1]','University of Ruhuna. Service Oriented Computing CSC 4222 Assignment 4 Sri Tel New Customer Experience. Supplied assignment brief, sections 5 and 6.','SOC-Assignment-4(Final-Group).pdf'),
('[2]','RabbitMQ. Consumer Acknowledgements and Publisher Confirms.','https://www.rabbitmq.com/docs/confirms'),
('[3]','RabbitMQ. Dead Letter Exchanges.','https://www.rabbitmq.com/docs/dlx'),
('[4]','FastAPI. OAuth2 with Password and Hashing and Bearer with JWT Tokens. Consulted for password hashing and token principles; the prototype uses a custom cookie session flow.','https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/'),
('[5]','Docker. Docker Compose.','https://docs.docker.com/compose/'),
('[6]','Kubernetes. StatefulSets.','https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/'),
('[7]','Kubernetes. Configure Liveness Readiness and Startup Probes.','https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/'),
('[8]','Mermaid. Flowcharts and Sequence Diagrams. Used for the original diagram drafts; final figures are redrawn as editable SVG.','https://mermaid.js.org/syntax/flowchart.html'),
]
for no,text,url in refs:
 para=p(no+' '+text);para.paragraph_format.space_after=Pt(2)
 r=p(url).runs[0];r.font.size=Pt(8.5)
h('Evidence catalogue')
for text in [
'Sri_Care/docs/verification/compose-tests.txt - recorded 12 passing tests in 29.06 seconds.',
'Sri_Care/docs/verification/kubernetes-tests.txt - recorded 12 passing tests in 32.62 seconds.',
'Sri_Care/backend/tests/test_journeys.py and scripts/demo.py - executable integration and outage scenarios.',
'Sri_Care/docs/verification.md - additional recovery, scaling and browser observations.',
'Sri_Care/compose.yaml and scripts/kubernetes.py - deployed component configuration.',
'Editable SVG and PNG diagrams accompany this report; source/build_diagrams.py regenerates them.',
'The accompanying screenshots folder contains synthetic desktop/mobile evidence captured 14 December 2026.',
'Sri_Care/docs/ui-review.md - final UI review scope and limitations.',
]:
 para=p(text);para.paragraph_format.space_after=Pt(4)
 for r in para.runs:r.font.size=Pt(9)
page('Appendix A Final interface evidence')
p('Final desktop captures show the customer workspace and service discovery. The source account and all bills are synthetic. No real financial transaction or telecom provisioning is represented.')
fig('services','Figure 9  Service catalogue with search and category filters',6.75,3.65)
fig('notifications','Figure 10  Inbox, unread count and channel preferences',6.75,3.65)
page('Appendix B Customer flow evidence')
p('The final checkout keeps provider simulation settings available under Demo payment options. The mobile bill layout preserves readable amounts and visible actions. These are interface captures, not additional evidence of successful backend settlement.')
fig('checkout','Figure 11  Simulated checkout and optional provider scenarios',6.75,3.7)
fig('mobile-bills','Figure 12  Responsive bills at 390-pixel viewport width',3.0,3.5)
page('Appendix C API and event examples')
p('These examples document the implemented contracts. Scenario fields select mock outcomes; they are not a production payment-provider contract. Identifiers below are illustrative, not credentials or live transaction references.')
h('Payment request and acknowledgement')
code('POST /api/payments\n{ "bill_id": "BILL-001-001",\n  "idempotency_key": "<request-uuid>", "scenario": "success" }\nResponse: HTTP 202 with payment record and current status.')
p('Amounts and customer ownership come from Billing; the browser cannot set the authoritative payment amount. HTTP 202 acknowledges acceptance only. Reusing the request identifier is idempotent; a pending or unknown provider result must not trigger a second charge.')
h('Service-change request')
code('PUT /api/services/roaming\n{ "target": "active", "scenario": "success" }\nResponse: HTTP 202 with message and operation_id.')
p('The service catalogue reports pending until provisioning confirms. A known rejection preserves the prior state. Idempotent requests for an already-confirmed target may return a message without creating a new operation.')
h('Domain event envelope')
code('{ "id": "<event-uuid>", "topic": "payment.succeeded",\n  "payload": { "user_id": "customer-001",\n    "payment_id": "<payment-uuid>", "bill_id": "BILL-001-001",\n    "amount_cents": 245000 } }')
p('The durable topic exchange is sricare.events. Billing records the event ID and bill update atomically. Consumers acknowledge processing after commitment. Publisher confirmations protect broker acceptance, not downstream completion.')
h('Pattern-to-problem mapping')
table(['Problem','Pattern','Implementation'],[
 ['Monthly alert bursts','Publish/subscribe','Separate Notifications queue and delivery jobs'],
 ['Database/broker dual write','Transactional outbox','Commit domain state and outbound fact together'],
 ['Repeated deliveries','Idempotent inbox','Record event ID with the receiving domain update'],
 ['Unknown provider result','Stable request ID and retry','Reconcile with the same provider identifier'],
])
page('Appendix D Reproducibility and evidence')
h('Source and evidence provenance')
p('Application revision add2f9090ca6569d13f61220710e357135e53e9b is available at https://github.com/NimnadaUGC/Sri-Care. Configuration is generated locally by scripts/setup.py; generated .env values and local-data are excluded from Git. The report is dated 14 December 2026.')
table(['Evidence','Date / scope','Interpretation'],[
 ['Compose integration log','27 November 2026; 12 passed, 29.06 s','Historical backend validation'],
 ['Kubernetes Job log','27 November 2026; 12 passed, 32.62 s','Historical cluster validation; cluster later removed'],
 ['Recovery / burst / replica notes','Development record in docs/verification.md','Recorded observations; no new outage logs claimed'],
 ['Final frontend build','14 December 2026; TypeScript + Vite','Current source builds successfully'],
 ['Final UI captures and review','14 December 2026; desktop and mobile','Current UI evidence; not a fresh integration-suite run'],
])
h('Repeatable checks')
code('python3 scripts/setup.py\ndocker compose up -d --build --wait\ndocker compose --profile test run --rm tests\npython3 scripts/demo.py notification-outage\npython3 scripts/demo.py broker-outage\npython3 scripts/demo.py burst --count 30')
p('Integration and demo commands mutate synthetic accounts/invoices; run them separately. Fresh registration requires an unused seeded subscriber. For Kubernetes cluster creation, image loading, port forwarding and scaling, follow infra/kubernetes/README.md. The report does not claim infrastructure high availability or production load testing.')
h('Submission deliverables')
p('Submit this PDF and a compressed clean source package; include README setup instructions and referenced evidence. The narrated screencast must be under ten minutes, explain architecture, alternatives, pattern rationale and security, and include both members with a brief functional demonstration. Follow the assignment brief for email and VLE submission. A public repository is supplementary to the required source archive and screencast.')

# Match the prior assignments' serif typography, retaining Arial inside diagrams.
for style in D.styles:
 if style.type == 1:
  style.font.name='Times New Roman'
  fonts=style.element.get_or_add_rPr().find(qn('w:rFonts'))
  if fonts is not None:
   for key in list(fonts.attrib):
    if 'Theme' in key:del fonts.attrib[key]
   for attr in ['ascii','hAnsi','eastAsia','cs']:fonts.set(qn('w:'+attr),'Times New Roman')
# Strip paragraph borders inherited from the default Word title style.
for node in list(D.styles.element.iter(qn('w:pBdr'))):node.getparent().remove(node)
for node in list(D.element.iter(qn('w:pBdr'))):node.getparent().remove(node)
D.save(OUT)
print(OUT)
