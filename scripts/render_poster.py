from PIL import Image, ImageDraw, ImageFont, ImageFilter
import qrcode
from pathlib import Path

W,H=943,1672
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'promo'/'project-asset-vault-poster.png'
HERO=Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_044351_ac34144b.png')
font='/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
def F(n): return ImageFont.truetype(font,n)
navy=(10,59,142); blue=(25,91,190); pale=(235,247,255); ink=(8,48,118); white=(255,255,255)
im=Image.new('RGB',(W,H),(235,247,255)); d=ImageDraw.Draw(im)
# top hero zone: retain exact template geometry; generated visual is clipped to its allowed right-side region.
hero_src=Image.open(HERO).convert('RGB')
hero=hero_src.copy(); hero.thumbnail((560,830)); im.paste(hero,(402,-10))
d.rounded_rectangle((47,59,330,116),30,fill=navy)
d.text((95,75),'“节点引擎”能力包',font=F(22),fill=white)
d.text((47,151),'项目资料库',font=F(66),fill=ink)
d.text((47,258),'把资料和链接沉淀下来，',font=F(27),fill=ink)
d.text((47,304),'都成为可持续使用的资产',font=F(27),fill=ink)
# CTA band
d.rounded_rectangle((47,426,895,557),26,fill=navy)
d.text((126,456),'不让重要资料散落，陪你把项目资料管好',font=F(33),fill=white)
d.text((326,509),'保存 · 分类 · 检索 · 复用',font=F(24),fill=white)
# capabilities panel
panel=(47,587,895,1158);d.rounded_rectangle(panel,26,fill=white)
d.text((392,613),'能力一览',font=F(40),fill=ink)
d.line((290,631,350,631),fill=(175,214,255),width=5);d.ellipse((342,623,354,635),fill=(101,165,245));d.line((590,631,650,631),fill=(175,214,255),width=5);d.ellipse((592,623,604,635),fill=(101,165,245))
items=[('1）资料分组','产品、客户、学习资料，一处清晰','folder'),('2）文件与链接归档','文件、网址、飞书链接都能保存','link'),('3）快速搜索调用','按项目、名称、正文快速找到','search'),('4）版本与回收站','新版不覆盖，误删还能恢复','history'),('5）关联项目资料','把资料和项目线索连接起来','nodes'),('6）按需自定义','分组、标签与工作流由您决定','tune')]
boxes=[(79,672,327,910),(351,672,593,910),(617,672,863,910),(79,931,327,1140),(351,931,593,1140),(617,931,863,1140)]
def icon(cx,cy,kind):
    if kind=='folder':
      d.rounded_rectangle((cx-37,cy-20,cx+37,cy+28),7,fill=(55,142,246));d.rounded_rectangle((cx-30,cy-30,cx+4,cy-13),5,fill=(98,178,255));d.rectangle((cx-20,cy-10,cx+22,cy+18),fill=(205,234,255))
    elif kind=='link':
      d.ellipse((cx-39,cy-18,cx+5,cy+20),outline=(48,158,232),width=9);d.ellipse((cx-5,cy-20,cx+39,cy+18),outline=(98,189,245),width=9)
    elif kind=='search':
      d.ellipse((cx-34,cy-35,cx+23,cy+22),outline=(27,157,226),width=9);d.line((cx+13,cy+15,cx+42,cy+43),fill=(27,157,226),width=10)
    elif kind=='history':
      d.rounded_rectangle((cx-36,cy-34,cx+36,cy+34),8,fill=(207,232,255),outline=(82,145,235),width=3);d.arc((cx-20,cy-18,cx+25,cy+26),15,330,fill=(42,122,225),width=6);d.polygon([(cx+18,cy-23),(cx+31,cy-15),(cx+17,cy-8)],fill=(42,122,225))
    elif kind=='nodes':
      for x,y in [(0,-27),(-29,11),(29,11),(0,33)]: d.ellipse((cx+x-10,cy+y-10,cx+x+10,cy+y+10),fill=(58,190,221));d.line((cx,cy-17,cx-23,cy+3),fill=(58,190,221),width=4);d.line((cx,cy-17,cx+23,cy+3),fill=(58,190,221),width=4);d.line((cx-22,cy+15,cx,cy+27),fill=(58,190,221),width=4);d.line((cx+22,cy+15,cx,cy+27),fill=(58,190,221),width=4)
    else:
      d.rounded_rectangle((cx-38,cy-32,cx+38,cy+32),12,fill=(209,234,255));
      for yy in (-15,0,15): d.line((cx-25,cy+yy,cx+25,cy+yy),fill=(54,130,222),width=5);d.ellipse((cx-5,cy+yy-6,cx+7,cy+yy+6),fill=(27,83,180))
for (title,sub,k),(x1,y1,x2,y2) in zip(items,boxes):
 d.rounded_rectangle((x1,y1,x2,y2),21,fill=(253,254,255),outline=(204,225,252),width=2)
 cx=(x1+x2)//2; icon(cx,y1+62,k); tw=d.textbbox((0,0),title,font=F(22))[2]; d.text((cx-tw//2,y1+157),title,font=F(22),fill=ink); sw=d.textbbox((0,0),sub,font=F(15))[2]; d.text((cx-sw//2,y1+194),sub,font=F(15),fill=(38,82,145))
# case zone
case=(47,1179,895,1452);d.rounded_rectangle(case,24,fill=(244,251,255),outline=(203,229,252),width=2)
casehero=hero_src.crop((210,380,900,1320)).resize((500,270)); im.paste(casehero,(48,1181));d=ImageDraw.Draw(im)
d.text((570,1244),'资料不只是保存，',font=F(37),fill=ink);d.text((570,1294),'更要随时能调用。',font=F(37),fill=ink);d.text((570,1357),'把文件、链接与结论，',font=F(20),fill=(29,75,138));d.text((570,1390),'沉淀为可复用的项目资产。',font=F(20),fill=(29,75,138))
# QR CTA
url='https://xyxw1234-bot.github.io/project-asset-vault-skill/promo/'
qr=qrcode.make(url).convert('RGB').resize((118,118))
d.rounded_rectangle((47,1478,895,1643),26,fill=navy);d.text((92,1518),'请扫码安装项目资料库',font=F(38),fill=white);d.text((92,1577),'长按识别二维码，复制安装文案后发送给节点引擎',font=F(19),fill=white);d.rounded_rectangle((694,1491,830,1626),12,fill=white);im.paste(qr,(703,1500))
im.save(OUT,quality=96)
print(OUT)
