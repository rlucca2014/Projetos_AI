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
    story += [Spacer(1,12), p('R. Joaquim Bernardes Borges, 794 - Centro - Itu/SP | (11) 4024-0420', 'SmallHotel'), Spacer(1,14), p('Previsão de estadias' if any(s.get('confirmation_status')=='planned' for s in stays) else 'Relatório de estadias', 'TitleHotel')]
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
        label = ('Creche #' if stay.get('service_type')=='daycare' else 'Estadia #') + str(stay['id']) + ' - ' + stay['name']
        label += ' (planejada, não confirmada)' if stay.get('confirmation_status')=='planned' else ' (confirmada)'
        dates = table([['Entrada (check-in)','Saída (check-out)'],[date(stay['start']),date(stay['end'])]],[width/2,width/2],True)
        story += [p(label,'StayHotel'),dates,Spacer(1,6)]
        if stay.get('legacy_pricing'):
            rows = [['Período','Quantidade','Valor unitário','Subtotal'],['Noites (histórico)',stay['nights'],money(stay['rate_cents']),money(stay.get('lodging_cents',stay['total_cents']))]]
        else:
            rows = [['Período','Quantidade','Valor unitário','Subtotal'],['Diária de creche' if stay.get('service_type')=='daycare' else 'Dia',stay['day_units'],money(stay['day_rate_cents']),money(stay['day_units']*stay['day_rate_cents'])],['Noite',stay['night_units'],money(stay['night_rate_cents']),money(stay['night_units']*stay['night_rate_cents'])]]
        if stay.get('transport_service','none')!='none': rows.append([stay['transport_label'],1,money(stay['transport_cents']),money(stay['transport_cents'])])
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

def tutor_excel(data, dog_id=None, owner=None, stay_id=None):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    dogs, stays, payments = select_report(data, dog_id, owner, stay_id)
    wb = Workbook(); summary = wb.active; summary.title = 'Resumo'
    def append(ws, row):
        ws.append(row)
        for cell in ws[ws.max_row]:
            # Export names as literal text, including names starting with '='.
            if isinstance(cell.value, str): cell.data_type = 's'
    def heading(ws, headers):
        append(ws, headers)
        for cell in ws[1]:
            cell.fill = PatternFill('solid', fgColor='28513F')
            cell.font = Font(name='Calibri', size=10, bold=True, color='FFFFFF')
        ws.row_dimensions[1].height = 30
        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = ws.dimensions
    def dt(value):
        return datetime.datetime.fromisoformat(value) if 'T' in value else datetime.date.fromisoformat(value)
    cash = '"R$" #,##0.00'
    append(summary, ['Titio Cachorrão', 'Previsão de estadias' if any(s.get('confirmation_status')=='planned' for s in stays) else 'Relatório para o tutor'])
    append(summary, ['Tutor', ', '.join(sorted({d['owner'] for d in dogs}))])
    append(summary, ['Cães', ', '.join(d['name'] for d in dogs)])
    append(summary, ['Emitido em (Brasília)', datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).replace(tzinfo=None)])
    summary['B4'].number_format = 'dd/mm/yyyy hh:mm'
    append(summary, ['Quantidade de estadias', len(stays)])
    for label, key in [('Total das estadias','total_cents'),('Pagamentos recebidos','paid_cents'),('Saldo a pagar','due_cents'),('Pago a maior (sem compensação automática)','credit_cents')]:
        append(summary, [label,sum(s.get(key,0) for s in stays)/100]); summary.cell(summary.max_row,2).number_format = cash
    append(summary, ['Períodos','Entrada e saída são as datas registradas no hotel. Registros antigos sem hora são indicados na aba Estadias.'])
    append(summary, ['Contato do hotel','(11) 4024-0420 - R. Joaquim Bernardes Borges, 794 - Centro - Itu/SP'])
    summary.column_dimensions['A'].width = 42; summary.column_dimensions['B'].width = 76
    summary.freeze_panes = 'B6'
    ws = wb.create_sheet('Estadias')
    heading(ws,['Estadia','Tutor','Cão','Entrada (check-in)','Saída (check-out)','Dias','Noites','Valor do dia','Valor da noite','Subtotal dia','Subtotal noite','Total','Pago','Saldo a pagar','Pago a maior','Situação','Informação de horário','Confirmação','Serviço de transporte','Valor do transporte','Hospedagem','Tipo de serviço'])
    for stay in stays:
        legacy = stay.get('legacy_pricing',False)
        days = 0 if legacy else stay['day_units']; nights = stay['nights'] if legacy else stay['night_units']
        day_rate = 0 if legacy else stay['day_rate_cents']; night_rate = stay['rate_cents'] if legacy else stay['night_rate_cents']
        append(ws,[stay['id'],stay['owner'],stay['name'],dt(stay['start']),dt(stay['end']),days,nights,day_rate/100,night_rate/100,days*day_rate/100,nights*night_rate/100,stay['total_cents']/100,stay['paid_cents']/100,stay['due_cents']/100,stay.get('credit_cents',0)/100,'Prevista' if stay['status']=='reserved' else 'Em andamento' if stay['status']=='present' else 'Encerrada','Hora não informada' if 'T' not in stay['start'] or 'T' not in stay['end'] else 'Horário de Brasília',stay.get('confirmation_status','confirmed'),stay.get('transport_label','Sem transporte'),stay.get('transport_cents',0)/100,stay.get('lodging_cents',stay['total_cents'])/100,stay.get('service_label','Hotel')])
        row = ws.max_row
        for col in (4,5): ws.cell(row,col).number_format = 'dd/mm/yyyy hh:mm' if isinstance(ws.cell(row,col).value,datetime.datetime) else 'dd/mm/yyyy'
        for col in (list(range(8,16))+[20,21]): ws.cell(row,col).number_format = cash
    ws.auto_filter.ref = ws.dimensions
    for col in range(1,23): ws.column_dimensions[get_column_letter(col)].width = 24 if col in (2,3,4,5,17) else 19
    ps = wb.create_sheet('Pagamentos'); heading(ps,['Estadia','Tutor','Cão','Data do pagamento','Forma','Valor recebido'])
    ids = {s['id']:s for s in stays}
    for receipt in sorted(payments,key=lambda p:(p['paid_on'],p['id'])):
        stay = ids[receipt['stay_id']]
        append(ps,[stay['id'],stay['owner'],stay['name'],datetime.date.fromisoformat(receipt['paid_on']),receipt['method'],receipt['amount_cents']/100])
        ps.cell(ps.max_row,4).number_format = 'dd/mm/yyyy'; ps.cell(ps.max_row,6).number_format = cash
    ps.auto_filter.ref = ps.dimensions
    for col in range(1,7): ps.column_dimensions[get_column_letter(col)].width = 24
    for sheet in wb:
        sheet.sheet_view.showGridLines = False
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = 'landscape' if sheet.title=='Estadias' else 'portrait'
        sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
        sheet.page_setup.fitToWidth = 1; sheet.page_setup.fitToHeight = 0
        sheet.print_options.horizontalCentered = True
        sheet.print_area = sheet.dimensions
        sheet.oddFooter.center.text = 'Titio Cachorrão - Página &P de &N'
        for row in sheet:
            sheet.row_dimensions[row[0].row].height = 32
            for cell in row:
                if cell.row!=1 or sheet.title=='Resumo':cell.font = Font(name='Calibri',size=10,color='253D30')
                cell.alignment = Alignment(vertical='center',wrap_text=True)
        if sheet.title!='Resumo':sheet.print_title_rows = '1:1'
    for cell in summary[1]:cell.font = Font(name='Calibri',size=14,bold=True,color='28513F')
    for row in (6,7,8,9):summary.cell(row,1).font = Font(name='Calibri',size=10,bold=True,color='28513F')
    for row in (10,11):summary.row_dimensions[row].height = 48
    output=BytesIO();wb.save(output);return output.getvalue()
