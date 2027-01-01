import json, re, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# Chorsoo 07:00 kurs rasmi: yuqorida dollar va banklar, pastida "Jahon bozori" (oltin, kumush, neft, mis).
# Foydalanish: python3 shablon.py data.json rasm.png
D=json.load(open(sys.argv[1],encoding="utf-8")); OUT=sys.argv[2] if len(sys.argv)>2 else "chorsoo_kurs.png"
def tut(v):   # o', g' va tutuq belgisi to'g'ri chiqsin
    if isinstance(v,str): return re.sub("'","\u2019",re.sub("(?<=[oOgG])'","\u2018",v))
    if isinstance(v,list): return [tut(x) for x in v]
    if isinstance(v,dict): return {k:tut(x) for k,x in v.items()}
    return v
D=tut(D)
S=3; W,H=1080,1350
NAVY=(20,40,76); CREAM=(242,237,227); TEAL=(18,134,144); LOGO=(26,160,170)
KUL=(98,108,128); OCH=(150,160,178); LINE=(212,207,197); QIZIL=(168,72,50)
import os
_SH=os.path.join(os.path.dirname(os.path.abspath(__file__)),"shrift")
SERIF=os.path.join(_SH,"LiberationSerif-%s.ttf")
SANS=os.path.join(_SH,"Inter-%s.otf")
def f(p,w,s): return ImageFont.truetype(p%w,int(s*S))
PX0,PX1,PY0,YIRT,PY1=72,1008,140,806,1214      # qog'oz va yirtish chizig'i

# qog'oz: yirtish joyida ikki chetidan o'yilgan
mask=Image.new("L",(W*S,H*S),0); m=ImageDraw.Draw(mask)
m.rectangle([PX0*S,PY0*S,PX1*S,PY1*S],fill=255)
for x in (PX0,PX1): m.ellipse([(x-17)*S,(YIRT-17)*S,(x+17)*S,(YIRT+17)*S],fill=0)
img=Image.new("RGB",(W*S,H*S),NAVY)
kich=mask.resize((W//2,H//2)).filter(ImageFilter.GaussianBlur(7)).resize((W*S,H*S)).point(lambda v:int(v*.36))
soya=Image.new("L",img.size,0); soya.paste(kich,(13*S,19*S)); img.paste((8,18,36),mask=soya)
img.paste(CREAM,mask=mask)
d=ImageDraw.Draw(img)
def T(x,y,t,font,c,a="ls"): d.text((x*S,y*S),t,font=font,fill=c,anchor=a)
def eni(t,font): return d.textlength(t,font=font)/S
def R(x0,y0,x1,y1,c): d.rectangle([x0*S,y0*S,x1*S-1,y1*S-1],fill=c)
def P(pts,c): d.polygon([(x*S,y*S) for x,y in pts],fill=c)
def uch(x,y,tepa,c,k=7):
    P([(x,y),(x+2*k,y),(x+k,y-1.6*k)] if tepa else [(x,y-1.6*k),(x+2*k,y-1.6*k),(x+k,y)],c)

# logo va sana
lf=f(SANS,"ExtraBold",46)
T(72,98,"Chor",lf,CREAM); T(72+eni("Chor",lf),98,"soo",lf,LOGO)
T(1008,96,D["sana"],f(SANS,"Medium",24),OCH,"rs")

# 1-qism: dollar
X0,X1=124,956
T(X0,204,"VALYUTA KURSI",f(SANS,"SemiBold",20),KUL)
kurs,farq=D["usd"]["kurs"],D["usd"]["farq"]; n=f"{abs(farq):.2f}".replace(".",",")
# katta yozuv: faqat kurs
hf=f(SERIF,"Bold",118); T(X0,352,kurs,hf,NAVY)
T(X0+eni(kurs+" ",hf),352,tut("so'm"),f(SERIF,"Bold",64),NAVY)
# ostida: Markaziy bank kursi va kechagidan o'zgarishi (faqat ▲ yoki ▼)
sf=f(SERIF,"Italic",34); a0="Markaziy bank kursi"
T(X0,424,a0,sf,KUL)
if farq:
    c=TEAL if farq>0 else QIZIL; x=X0+eni(a0+"   ",sf)
    uch(x,420,farq>0,c,8.5); T(x+26,424,tut(f"{n} so'm"),f(SERIF,"Bold",34),c)
R(X0,456,X1,457.4,NAVY)
R(540,478,541,708,LINE)
for k,(nom,rows) in enumerate((("SOTSANGIZ",D["sotish"]),("OLSANGIZ",D["olish"]))):
    x=X0+k*444; xr=x+388
    T(x,498,nom,f(SANS,"SemiBold",20),KUL)
    for i,(bank,v) in enumerate(rows[:3]):
        c=TEAL; w="Bold"      # hamma bank bir xil rangda
        T(x,562+i*66,bank,f(SERIF,w,32),c); T(xr,562+i*66,v,f(SERIF,w,40),c,"rs")
if not D["sotish"] and not D["olish"]:
    for x in (X0,X0+444): T(x,562,tut("hozircha ma'lumot yo'q"),f(SERIF,"Italic",30),KUL)
if D.get("izoh"): T(X0,762,D["izoh"],f(SERIF,"Italic",27),NAVY)

# yirtish chizig'i
x=PX0+34
while x<PX1-30: d.ellipse([(x-2.6)*S,(YIRT-2.6)*S,(x+2.6)*S,(YIRT+2.6)*S],fill=NAVY); x+=14.2

# 2-qism: jahon bozori
T(X0,862,"JAHON BOZORI",f(SANS,"SemiBold",20),KUL)
T(X1,862,D["bozor_sana"],f(SANS,"Regular",20),KUL,"rs")

RANG={"oltin":((246,214,120),(217,170,58),(170,124,30),(112,78,12)),
      "kumush":((232,235,239),(188,195,204),(138,147,160),(78,88,104)),
      "mis":((236,170,132),(200,116,76),(148,76,46),(92,42,22))}
def quyma(cx,yb,tur,belgi):          # ustiga kimyoviy belgisi zarb qilingan quyma
    och,old,yon,yozuv=RANG[tur]; g=44; t=31; h=46; dx,dy=20,17
    yt=yb-h
    P([(cx-g-9-dx*.2,yb),(cx+g+9,yb),(cx+t+2,yt),(cx-t-12,yt)],old)
    P([(cx-t-12,yt),(cx+t+2,yt),(cx+t+dx-4,yt-dy),(cx-t-12+dx+4,yt-dy)],och)
    P([(cx+g+9,yb),(cx+t+2,yt),(cx+t+dx-4,yt-dy),(cx+g+9+dx-2,yb-dy)],yon)
    bf=f(SERIF,"Bold",34)
    T(cx-5,yb-11+1.4,belgi,bf,och,"ms"); T(cx-5,yb-11,belgi,bf,yozuv,"ms")
def bochka(cx,yb):
    g=31; h=58; e=9; a,b,c=(38,66,112),(20,40,76),(92,120,166)
    d.ellipse([(cx-g)*S,(yb-2*e)*S,(cx+g)*S,yb*S],fill=b); R(cx-g,yb-e-h+e,cx+g,yb-e,b)
    R(cx-g+7,yb-h+4,cx-g+13,yb-e+3,a)
    for yy in (yb-25,yb-43):
        d.arc([(cx-g)*S,(yy-e)*S,(cx+g)*S,(yy+e)*S],0,180,fill=c,width=int(2.4*S))
    d.ellipse([(cx-g)*S,(yb-h-e)*S,(cx+g)*S,(yb-h+e)*S],fill=c)
    d.ellipse([(cx-g+5)*S,(yb-h-e+3)*S,(cx+g-5)*S,(yb-h+e-2)*S],fill=a)
    d.ellipse([(cx+8)*S,(yb-h-2)*S,(cx+17)*S,(yb-h+2.5)*S],fill=c)

B=D["bozor"]; kw=(X1-X0)/max(len(B),1)
if not B: T(540,1000,tut("hozircha ma'lumot yo'q"),f(SERIF,"Italic",30),KUL,"ms")
for i,b in enumerate(B):
    cx=X0+kw*(i+.5)
    if i: R(X0+kw*i,892,X0+kw*i+1,1104,LINE)
    bochka(cx,964) if b["tur"]=="neft" else quyma(cx,964,b["tur"],b["belgi"])
    nf=f(SANS,"SemiBold",21); uf=f(SANS,"Regular",18)
    T(cx,1004,b["nom"],nf,NAVY,"ms")
    T(cx,1028,b["birlik"],uf,KUL,"ms")
    T(cx,1072,b["narx"],f(SERIF,"Bold",40),NAVY,"ms")
    o=b["foiz"]
    if o is None: continue      # kunlik o'zgarishi noma'lum: hech narsa yozilmaydi
    c=TEAL if o>0 else QIZIL if o<0 else KUL
    t=f"{abs(o):.1f}%".replace(".",","); ff=f(SANS,"SemiBold",20); w=eni(t,ff)+20
    if o: uch(cx-w/2,1101,o>0,c,6.5); T(cx-w/2+20,1102,t,ff,c)
    else: T(cx,1102,"o\u2018zgarmadi",ff,c,"ms")

# quyma: o'zimizda qancha
R(X0,1130,X1,1131,LINE)
qf=f(SERIF,"Italic",27); qb=f(SERIF,"Bold",27)
def qator(x,y,a,b,right=False):
    if right: x=x-eni(a+" ",qf)-eni(b,qb)
    T(x,y,a+" ",qf,NAVY); T(x+eni(a+" ",qf),y,b,qb,NAVY)
Q=D["quyma"]
T(X0,1174,Q["nom"],qf,NAVY)
qator(X1,1174,"narxi",Q["sotish"],True)

T(540,1278,tut("Narxlar kun davomida o'zgarishi mumkin."),f(SANS,"Regular",20),OCH,"ms")
T(540,1310,D["manba"],f(SANS,"Regular",20),OCH,"ms")
img.resize((W,H),Image.LANCZOS).save(OUT)
