from pathlib import Path
from html import escape
import subprocess
OUT=Path(__file__).resolve().parents[1]/'figures'
INK='#24384d'; BLUE='#eaf0f7'; GREEN='#eaf3ef'; SAND='#fbf2e7'; GREY='#f6f7f9'
class Diagram:
 def __init__(self,w,h):
  self.w=w;self.h=h;self.items=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10Z" fill="#53677b"/></marker></defs><rect width="100%" height="100%" fill="white"/>']
 def text(self,x,y,lines,size=18,bold=False,color=INK,anchor='middle'):
  for i,line in enumerate(lines.split('\n')):self.items.append(f'<text x="{x}" y="{y+i*(size+7)}" font-family="Arial, sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}" fill="{color}">{escape(line)}</text>')
 def box(self,x,y,w,h,title,sub='',fill=BLUE,dash=False):
  self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{fill}" stroke="#96a9ba" stroke-width="1.5" '+('stroke-dasharray="6 4"' if dash else '')+'/>')
  self.text(x+w/2,y+28,title,20,True)
  if sub:self.text(x+w/2,y+54,sub,18)
 def edge(self,pts,dash=False,arrow=True):
  self.items.append('<path d="'+' '.join(('M' if i==0 else 'L')+f'{x},{y}' for i,(x,y) in enumerate(pts))+'" fill="none" stroke="#53677b" stroke-width="1.7" '+('stroke-dasharray="6 4" ' if dash else '')+('marker-end="url(#a)"' if arrow else '')+'/>')
 def note(self,x,y,t):self.text(x,y,t,17,color='#596c7c')
 def save(self,name):
  p=OUT/(name+'.svg');p.write_text(''.join(self.items)+'</svg>');subprocess.run(['rsvg-convert','-w','2400','-o',str(OUT/(name+'.png')),str(p)],check=True)
# 1: conceptual responsibility layers
D=Diagram(1000,620)
D.box(90,15,330,70,'Customer web portal','Implemented thin client')
D.box(580,15,330,70,'iOS / Android','Future clients',dash=True,fill=GREY)
D.edge([(255,85),(255,115),(500,115),(500,140)]);D.edge([(745,85),(745,115),(500,115)],True,False)
D.box(325,140,350,65,'Common API entry point','REST / JSON')
D.edge([(500,205),(500,245)])
D.box(60,245,880,85,'Business capabilities','Identity     Billing     Payments     Subscriptions     Notifications')
D.edge([(280,330),(280,380)]);D.edge([(720,330),(720,380)],True)
D.box(60,380,420,85,'External REST adapters','Payment gateway and provisioning mocks',SAND)
D.box(520,380,420,85,'Asynchronous event channel','Domain facts and independent consumers',GREEN)
D.edge([(730,465),(730,510)])
D.box(520,510,420,80,'Best-effort alert delivery','Local email; simulated SMS / push',GREEN)
D.note(260,550,'Owning services retain business rules.\nClients do not decide confirmed state.')
D.save('01_conceptual')
# 2: deployment, exact processes and data mapping
D=Diagram(1100,810)
D.box(340,10,420,65,'Web: React + NGINX','Host 8080 → container 80')
D.edge([(550,75),(550,100)])
D.box(340,100,420,65,'API gateway: NGINX','Port 8080; five public route groups')
D.edge([(550,165),(550,195)],arrow=False);D.edge([(100,195),(1000,195)],arrow=False)
services=[('Identity','/auth'),('Billing','/bills'),('Payments','/payments'),('Subscriptions','/services'),('Notifications','/notifications')]
for i,(title,route) in enumerate(services):
 x=20+i*220;cx=x+90;D.edge([(cx,195),(cx,220)]);D.box(x,220,180,75,title,route)
D.edge([(550,295),(550,335),(440,335),(440,355)])
D.edge([(770,295),(770,335),(660,335),(660,355)])
D.box(350,355,180,65,'Payment mock','REST, port 8000',SAND)
D.box(570,355,180,65,'Provisioning','REST, port 8000',SAND)
D.note(550,448,'Payments → payment mock; Subscriptions → provisioning mock')
D.box(20,480,480,120,'RabbitMQ','Billing, Payments, Subscriptions publish facts.\nBilling and Notifications consume.\nDurable queues and dead-letter exchange.',GREEN)
D.box(600,480,480,120,'Mailpit','Identity sends verification email directly.\nNotifications sends queued account alerts.\nSMTP 1025; local inbox 18025.',GREEN)
D.box(20,630,1060,150,'PostgreSQL: one physical server, seven owned databases','Identity → identity; Billing → billing; Payments → payments; Subscriptions → subscriptions\nNotifications → notifications; payment mock → mock_payment; provisioning mock → mock_provisioning\nNo cross-service table joins. Payments → Billing and session checks → Identity use REST.',GREY)
D.save('02_implementation')
# 3 monolith
D=Diagram(1000,330)
D.box(15,110,190,80,'Clients','Web / mobile');D.box(290,75,360,150,'Modular application','Identity and Billing\nPayments and Subscriptions\nOne release boundary')
D.edge([(205,150),(290,150)]);D.box(760,10,225,75,'Shared database','Local transactions',GREY);D.edge([(650,110),(705,110),(705,48),(760,48)])
D.box(760,125,225,75,'REST providers','External adapters',SAND);D.edge([(650,150),(705,150),(705,163),(760,163)])
D.box(760,240,225,75,'Alert worker','Broker-backed',GREEN);D.edge([(650,195),(705,195),(705,278),(760,278)],True)
D.save('03_monolith')
# 4 SOA
D=Diagram(1000,330)
D.box(15,110,180,80,'Clients','Web / mobile');D.box(255,110,210,80,'Care facade','Customer APIs');D.box(525,75,225,150,'Enterprise bus','Route / transform\nOrchestrate\nGovern integrations')
D.edge([(195,150),(255,150)]);D.edge([(465,150),(525,150)])
D.box(810,20,180,85,'Services','Vendor adapters',SAND);D.edge([(750,115),(780,115),(780,62),(810,62)])
D.box(810,220,180,85,'Alerts','Broker / workers',GREEN);D.edge([(750,190),(780,190),(780,262),(810,262)],True)
D.save('04_esb')
# 5 account lifecycle
D=Diagram(1000,620)
D.box(280,15,440,70,'Existing subscriber mobile number','Registration or password recovery')
D.edge([(500,85),(500,115)]);D.box(280,115,440,80,'Identity checks the subscriber registry','Generic reply; code to existing email only')
D.edge([(500,195),(500,225)]);D.box(280,225,440,80,'Submit verification code + new password','Six digits; code expires after ten minutes')
D.edge([(500,305),(500,345)]);D.box(280,345,440,80,'Validate unused challenge','Correct code, expiry and attempt budget')
D.edge([(280,385),(140,385),(140,460)]);D.note(170,365,'Invalid')
D.box(20,460,240,80,'Reject / retry','Request a new code',SAND)
D.edge([(500,425),(500,460)]);D.note(550,448,'Valid')
D.box(330,460,390,80,'Save Argon2 password hash','Consume codes; revoke old sessions',GREEN)
D.edge([(720,500),(795,500)]);D.box(795,460,185,80,'Sign in','New session')
D.note(500,590,'No staff approval step. Registration cannot replace the pre-existing contact destination.')
D.save('05_accounts')
# 6 sequence, consistent horizontal arrows
D=Diagram(1100,760);xs=[100,330,550,780,1000];titles=['Portal','Payments','Billing','Gateway mock','RabbitMQ']
for x,t in zip(xs,titles):
 D.box(x-80,10,160,48,t);D.edge([(x,58),(x,725)],True,False)
def msg(a,b,y,label,dash=False):
 D.edge([(xs[a],y),(xs[b],y)],dash);D.text((xs[a]+xs[b])/2,y-9,label,18)
msg(0,1,105,'1  Bill ID + request UUID');msg(1,2,155,'2  Validate ownership / amount');msg(2,1,205,'3  Owned unpaid invoice',True)
D.note(330,245,'4  Commit pending job + bill lock')
msg(1,0,285,'5  HTTP 202 accepted',True);msg(1,3,335,'6  Charge using stable payment ID');msg(3,1,385,'7  Stored success reference',True)
D.note(330,425,'8  Commit result + outbox')
msg(1,4,470,'9  payment.succeeded',True);msg(4,2,520,'10  Consume payment fact',True)
D.note(550,560,'11  Settle invoice + inbox ID')
msg(2,4,600,'12  bill.paid → notifications',True);msg(0,2,650,'13  Refresh invoice through API');msg(2,0,700,'14  Paid status',True)
D.note(550,750,'Proxy/gateway hops omitted. Dashed arrows represent replies or asynchronous event delivery.')
D.save('06_payment')
# 7 chat future architecture
D=Diagram(1000,570)
D.box(30,15,300,70,'Customer client','Web or mobile',dash=True);D.box(670,15,300,70,'Care agent console','Assigned conversations',dash=True)
D.edge([(180,85),(180,120),(500,120),(500,150)]);D.edge([(820,85),(820,120),(500,120)],arrow=False)
D.box(300,150,400,70,'WebSocket gateway','WSS; origin + authentication checks',dash=True)
D.edge([(400,220),(400,255),(225,255),(225,285)]);D.edge([(600,220),(600,255),(775,255),(775,285)])
D.box(60,285,330,85,'Chat instance A','Authorise, persist, acknowledge',dash=True);D.box(610,285,330,85,'Chat instance B','Authorise, persist, acknowledge',dash=True)
D.edge([(225,370),(225,392)],arrow=False);D.edge([(775,370),(775,392)],arrow=False);D.edge([(225,392),(775,392)],arrow=False);D.edge([(225,392),(225,410)]);D.edge([(775,392),(775,410)])
D.box(60,410,330,85,'Conversation storage','Messages, sequence, receipts',GREY,True);D.box(610,410,330,85,'Shared event routing','Reach sockets on other instances',GREEN,True)
D.edge([(390,325),(610,325)],True);D.note(500,310,'Events')
D.note(500,545,'Proposed only. Reconnect with last sequence; replay missed messages from persistent history.')
D.save('07_chat')
print('Generated seven SVG / PNG diagram pairs.')
