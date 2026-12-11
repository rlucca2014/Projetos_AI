"""Client-facing stay statements. Internal notes never appear in these PDFs."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
import datetime
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, Image, KeepTogether, Flowable


def money(cents):
    amount = int(cents or 0)
    whole, fraction = divmod(abs(amount), 100)
    return ('-' if amount < 0 else '') + 'R$ ' + format(whole, ',').replace(',', '.') + ',' + str(fraction).zfill(2)


def date(value):
    if not value:
        return '-'
    parsed = datetime.datetime.fromisoformat(value)
    return parsed.strftime('%d/%m/%Y %H:%M') if 'T' in value else parsed.strftime('%d/%m/%Y') + ' (hora não informada)'


def select_report(data, dog_id=None, owner=None, stay_id=None):
    if dog_id is None and not owner:
        raise ValueError('Selecione um tutor ou um cão para gerar o relatório.')
    dogs = [d for d in data['dogs'] if (dog_id is None or d['id'] == dog_id) and (not owner or d['owner'] == owner)]
    if not dogs:
        raise ValueError('Cão ou tutor não encontrado.')
    ids = {d['id'] for d in dogs}
    stays = sorted([s for s in data['stays'] if s['dog_id'] in ids and (stay_id is None or s['id'] == stay_id)], key=lambda s: (s['start'], s['id']))
    if stay_id is not None and not stays:
        raise ValueError('A estadia selecionada não pertence ao cão ou tutor informado.')
    stay_ids = {s['id'] for s in stays}
    payments = [p for p in data.get('payments', []) if p['stay_id'] in stay_ids]
    return dogs, stays, payments


def tutor_pdf(data, dog_id=None, owner=None, stay_id=None):
    dogs, stays, payments = select_report(data, dog_id, owner, stay_id)
    output = BytesIO()
    green = colors.HexColor('#28513F')
    light = colors.HexColor('#EFF4EF')
    muted = colors.HexColor('#5D6A63')
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='Brand', fontName='Helvetica-Bold', fontSize=21, leading=25, textColor=green, spaceAfter=5))
    styles.add(ParagraphStyle(name='TitleHotel', fontName='Helvetica-Bold', fontSize=17, leading=21, textColor=green, spaceAfter=12))
    styles.add(ParagraphStyle(name='CopyHotel', fontName='Helvetica', fontSize=9, leading=13, spaceAfter=6))
    styles.add(ParagraphStyle(name='SmallHotel', fontName='Helvetica', fontSize=8, leading=11, textColor=muted, spaceAfter=4))
    styles.add(ParagraphStyle(name='StayHotel', fontName='Helvetica-Bold', fontSize=11, leading=15, textColor=green, spaceBefore=14, spaceAfter=8, keepWithNext=True))
    styles.add(ParagraphStyle(name='RightHotel', parent=styles['CopyHotel'], alignment=TA_RIGHT))
    def p(text, style='CopyHotel'):
        return Paragraph(escape(str(text)), styles[style])
    def table(rows, widths, header=False):
        rendered = [[p(cell) for cell in row] for row in rows]
        t = Table(rendered, colWidths=widths, repeatRows=1 if header else 0, hAlign='LEFT')
        commands = [('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),9),('RIGHTPADDING',(0,0),(-1,-1),9),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,-1),0.4,colors.HexColor('#DBE5DE'))]
        if header:
            commands += [('BACKGROUND',(0,0),(-1,0),light)]
        t.setStyle(TableStyle(commands))
        return t
    doc = SimpleDocTemplate(output, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=35, bottomMargin=42, title='Relatório de estadias - Titio Cachorrão', author='Titio Cachorrão')
    width = A4[0] - 80
    story = []
    class HotelLogo(Flowable):
        width = height = 52
        def draw(self):
            canvas = self.canv
            canvas.saveState()
            clip = canvas.beginPath(); clip.circle(26,26,26)
            canvas.clipPath(clip,stroke=0,fill=0)
            # Show only the circular dog avatar from the supplied brand reference.
            scale=52/151
            canvas.drawImage(str(logo),-61*scale,-27*scale,width=835*scale,height=225*scale,mask='auto')
            canvas.restoreState()
    logo = Path(__file__).resolve().parent.parent/'frontend'/'marca-referencia.png'
    brand = [p('Titio Cachorrão', 'Brand'), p('Há mais de 30 anos cuidando do seu pet!', 'SmallHotel')]
    if logo.exists():
        top = Table([[HotelLogo(), brand]], colWidths=[65, width-65])
        top.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LEFTPADDING',(0,0),(-1,-1),0)]))
        story.append(top)
    else:
        story.extend(brand)
    story += [Spacer(1,12), p('R. Joaquim Bernardes Borges, 794 - Centro - Itu/SP | (11) 4024-0420', 'SmallHotel'), Spacer(1,14), p('Relatório de estadias', 'TitleHotel')]
    owners = sorted({d['owner'] for d in dogs})
    story += [p('Tutor: ' + ', '.join(owners)), p('Cão: ' + dogs[0]['name']) if len(dogs)==1 else p('Cães: ' + ', '.join(d['name'] for d in dogs))]
    generated = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).strftime('%d/%m/%Y às %H:%M')
    story += [p('Emitido em ' + generated + ' - horário de Brasília', 'SmallHotel')]
    total = sum(s['total_cents'] for s in stays)
    paid = sum(s['paid_cents'] for s in stays)
    due = sum(s['due_cents'] for s in stays)
    credit = sum(s.get('credit_cents',0) for s in stays)
    summary = [['Estadias','Total das estadias','Pagamentos recebidos','Saldo a pagar'],[str(len(stays)),money(total),money(paid),money(due)]]
    story += [Spacer(1,10),table(summary,[width*.13,width*.29,width*.29,width*.29],True)]
    if credit:
        story.append(p('Valor pago a maior: ' + money(credit) + '. Não compensado automaticamente entre estadias.'))
    story += [Spacer(1,8),p('Entrada e saída correspondem às datas e horas registradas no hotel. Estadias futuras são identificadas como previstas.', 'SmallHotel')]
    if not stays:
        story += [Spacer(1,18),p('Não há estadias cadastradas para esta seleção.')]
    for stay in stays:
        label = 'Estadia #' + str(stay['id']) + ' - ' + stay['name']
        if stay['status']=='reserved': label += ' (prevista)'
        dates = table([['Entrada (check-in)','Saída (check-out)'],[date(stay['start']),date(stay['end'])]],[width/2,width/2],True)
        story += [p(label,'StayHotel'),dates,Spacer(1,6)]
        if stay.get('legacy_pricing'):
            rows = [['Período','Quantidade','Valor unitário','Subtotal'],['Noites (histórico)',stay['nights'],money(stay['rate_cents']),money(stay['total_cents'])]]
        else:
            rows = [['Período','Quantidade','Valor unitário','Subtotal'],['Dia',stay['day_units'],money(stay['day_rate_cents']),money(stay['day_units']*stay['day_rate_cents'])],['Noite',stay['night_units'],money(stay['night_rate_cents']),money(stay['night_units']*stay['night_rate_cents'])]]
        story.append(table(rows,[width*.28,width*.16,width*.28,width*.28],True))
        settlement = 'Total: ' + money(stay['total_cents']) + ' | Pago: ' + money(stay['paid_cents']) + ' | Saldo: ' + money(stay['due_cents'])
        if stay.get('credit_cents',0): settlement += ' | Pago a maior: ' + money(stay['credit_cents'])
        story += [Spacer(1,6),p(settlement)]
        receipts = sorted([r for r in payments if r['stay_id']==stay['id']], key=lambda r:(r['paid_on'],r['id']))
        if receipts:
            story.append(table([['Data do pagamento','Forma','Valor recebido']]+[[date(r['paid_on']).split(' (')[0],r['method'],money(r['amount_cents'])] for r in receipts],[width*.3,width*.4,width*.3],True))
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor('#DBE5DE')); canvas.line(40,32,A4[0]-40,32)
        canvas.setFont('Helvetica',8); canvas.setFillColor(muted)
        canvas.drawString(40,21,'Titio Cachorrão - Relatório para o tutor')
        if doc.page>1: canvas.drawString(40,A4[1]-22,'Titio Cachorrão | Tutor: '+', '.join(owners)[:80])
        canvas.drawRightString(A4[0]-40,21,'Página '+str(doc.page))
        canvas.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return output.getvalue()
