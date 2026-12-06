"""Persistent weekly backup scheduling and email notifications."""
import datetime as dt
import json
import os
import re
import uuid
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo

TZ = ZoneInfo('America/Sao_Paulo')
UTC = dt.timezone.utc
TABLES = ('backup_schedule', 'backup_runs')


def utcnow():
    return dt.datetime.now(UTC)


def stamp(value):
    return value.astimezone(UTC).isoformat(timespec='seconds')


def next_occurrence(weekday, run_time, after):
    local = after.astimezone(TZ)
    hour, minute = map(int, run_time.split(':'))
    target = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    target += dt.timedelta(days=(weekday - local.weekday()) % 7)
    if target <= local:
        target += dt.timedelta(days=7)
    return stamp(target)


def init(c, identity):
    c.execute('CREATE TABLE IF NOT EXISTS backup_schedule(id INTEGER PRIMARY KEY,enabled INTEGER NOT NULL,weekday INTEGER NOT NULL,run_time TEXT NOT NULL,recipient TEXT NOT NULL,next_run TEXT NOT NULL,last_check TEXT)')
    c.execute(f'CREATE TABLE IF NOT EXISTS backup_runs(id {identity},run_key TEXT NOT NULL UNIQUE,trigger_kind TEXT NOT NULL,scheduled_for TEXT,started_at TEXT NOT NULL,finished_at TEXT,recipient TEXT NOT NULL,backup_status TEXT NOT NULL,email_status TEXT NOT NULL,report TEXT,error TEXT,email_error TEXT)')
    c.execute('INSERT INTO backup_schedule(id,enabled,weekday,run_time,recipient,next_run) VALUES(1,1,4,?,?,?) ON CONFLICT(id) DO NOTHING', ('19:00', 'rlucca2014@gmail.com', next_occurrence(4, '19:00', utcnow())))


def status(c):
    schedule = dict(c.execute('SELECT * FROM backup_schedule WHERE id=1').fetchone())
    schedule['timezone'] = 'America/Sao_Paulo'
    return schedule


def history(c):
    rows = [dict(r) for r in c.execute('SELECT * FROM backup_runs ORDER BY id DESC LIMIT 20')]
    for row in rows:
        row['report'] = json.loads(row['report']) if row['report'] else None
    return rows


def save(c, data, now=None):
    now = now or utcnow()
    weekday = int(data['weekday'])
    run_time = str(data['run_time'])
    recipient = str(data['recipient']).strip()
    if not 0 <= weekday <= 6 or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', run_time):
        raise ValueError('Selecione um dia da semana e horário válido.')
    if len(recipient) > 254 or not re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+', recipient):
        raise ValueError('Informe um e-mail válido para receber o aviso.')
    if not isinstance(data['enabled'], bool):
        raise ValueError('Informe se o agendamento está ativo.')
    previous = status(c)
    # Saving an unchanged schedule does not postpone a pending execution.
    changed = weekday != previous['weekday'] or run_time != previous['run_time'] or (data['enabled'] and not previous['enabled'])
    due = next_occurrence(weekday, run_time, now) if changed else previous['next_run']
    c.execute('UPDATE backup_schedule SET enabled=?,weekday=?,run_time=?,recipient=?,next_run=? WHERE id=1', (int(data['enabled']), weekday, run_time, recipient, due))
    return status(c)


def claim(c, postgres=False, scheduled=False, now=None):
    now = now or utcnow()
    row = c.execute('SELECT * FROM backup_schedule WHERE id=1' + (' FOR UPDATE' if postgres else '')).fetchone()
    schedule = dict(row)
    due = schedule['next_run']
    if scheduled:
        c.execute('UPDATE backup_schedule SET last_check=? WHERE id=1', (stamp(now),))
        if not schedule['enabled'] or dt.datetime.fromisoformat(due) > now:
            return None
        run_key = 'weekly-' + due
        # Move forward atomically with the unique run record: concurrent calls cannot duplicate it.
        c.execute('UPDATE backup_schedule SET next_run=? WHERE id=1', (next_occurrence(schedule['weekday'], schedule['run_time'], now),))
        if c.execute('SELECT id FROM backup_runs WHERE run_key=?', (run_key,)).fetchone():
            return None
    else:
        run_key = 'manual-' + uuid.uuid4().hex
    c.execute('INSERT INTO backup_runs(run_key,trigger_kind,scheduled_for,started_at,recipient,backup_status,email_status) VALUES(?,?,?,?,?,?,?)', (run_key, 'scheduled' if scheduled else 'manual', due if scheduled else None, stamp(now), schedule['recipient'], 'running', 'pending'))
    return dict(c.execute('SELECT * FROM backup_runs WHERE run_key=?', (run_key,)).fetchone())


def email_configured():
    return bool(os.environ.get('RESEND_API_KEY'))


def send_notice(report, recipient, run_key):
    if not email_configured():
        return 'not_configured', 'Configure RESEND_API_KEY no Render para enviar os avisos.'
    body = '\n'.join([
        'O backup do banco do Titio Cachorrão foi concluído e verificado no GitHub.',
        'Data: ' + dt.datetime.fromisoformat(report['created_at']).astimezone(TZ).strftime('%d/%m/%Y %H:%M:%S (Brasília)'),
        'Arquivo privado: ' + report['url'],
        'Tamanho: ' + str(report['size_bytes']) + ' bytes',
        'Registros: ' + ', '.join(t + ': ' + str(n) for t, n in report['counts'].items()),
        'SHA-256: ' + report['sha256'],
        'É necessário entrar na sua conta GitHub para abrir o arquivo. O banco não está anexado ao e-mail.',
    ])
    request = Request('https://api.resend.com/emails', method='POST', data=json.dumps({'from': os.environ.get('BACKUP_EMAIL_FROM', 'Titio Cachorrão <onboarding@resend.dev>'), 'to': [recipient], 'subject': 'Titio Cachorrão: backup concluído', 'text': body}).encode(), headers={'Authorization': 'Bearer ' + os.environ['RESEND_API_KEY'], 'Content-Type': 'application/json', 'User-Agent': 'Titio-Cachorrao-Backup', 'Idempotency-Key': 'hotel-backup-' + run_key})
    try:
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
        if not result.get('id'):
            raise ValueError('Sem confirmação do provedor')
        return 'accepted', None
    except (HTTPError, URLError, TimeoutError, ValueError):
        return 'failed', 'O backup foi salvo, mas o provedor não confirmou o envio do e-mail. Confira a chave, o remetente e o destinatário no Resend.'


def execute(connect, backup_snapshot, save_backup, postgres=False, scheduled=False, now=None):
    with connect() as c:
        job = claim(c, postgres, scheduled, now)
    if not job:
        return {'ok': True, 'skipped': True}
    try:
        with connect() as c:
            snapshot = backup_snapshot(c)
        report = save_backup(snapshot)
    except Exception:
        with connect() as c:
            c.execute('UPDATE backup_runs SET backup_status=?,email_status=?,error=?,finished_at=? WHERE run_key=?', ('failed', 'not_sent', 'Backup não confirmado. Confira as permissões e a conexão ao GitHub. Antes de repetir, verifique se o arquivo foi criado.', stamp(utcnow()), job['run_key']))
        raise ValueError('O backup não foi confirmado. Consulte o histórico no ADMIN e o repositório antes de tentar novamente.') from None
    # Persist successful storage BEFORE email. A notification failure never discards the backup.
    with connect() as c:
        c.execute('UPDATE backup_runs SET backup_status=?,report=?,finished_at=? WHERE run_key=?', ('succeeded', json.dumps(report), stamp(utcnow()), job['run_key']))
    email_status, error = send_notice(report, job['recipient'], job['run_key'])
    with connect() as c:
        c.execute('UPDATE backup_runs SET email_status=?,email_error=? WHERE run_key=?', (email_status, error, job['run_key']))
    return {**report, 'run_id': job['id'], 'email_status': email_status, 'email_error': error}


def retry_notice(connect, run_id, postgres=False):
    # Keep the row locked to serialize concurrent retries; the provider also receives an idempotency key.
    with connect() as c:
        row = c.execute('SELECT * FROM backup_runs WHERE id=?' + (' FOR UPDATE' if postgres else ''), (run_id,)).fetchone()
        if not row or row['backup_status'] != 'succeeded' or not row['report']:
            raise ValueError('Não há backup concluído para reenviar este aviso.')
        job = dict(row)
        if job['email_status'] == 'accepted':
            return {'ok': True, 'email_status': 'accepted'}
        email_status, error = send_notice(json.loads(job['report']), job['recipient'], job['run_key'])
        c.execute('UPDATE backup_runs SET email_status=?,email_error=? WHERE id=?', (email_status, error, run_id))
        return {'ok': True, 'email_status': email_status, 'email_error': error}


_oidc_client = None


def authorize_oidc(authorization):
    """Accept only the dedicated workflow on the trusted repository's main branch."""
    global _oidc_client
    if not authorization.startswith('Bearer ') or len(authorization) > 20000:
        return None
    token = authorization[7:]
    try:
        import jwt
        if _oidc_client is None:
            _oidc_client = jwt.PyJWKClient('https://token.actions.githubusercontent.com/.well-known/jwks', timeout=15)
        key = _oidc_client.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=['RS256'], issuer='https://token.actions.githubusercontent.com', audience='titio-cachorrao-backup', options={'require': ['exp', 'iat', 'nbf', 'sub', 'repository', 'ref', 'workflow_ref', 'event_name', 'repository_id', 'repository_owner_id']}, leeway=15)
        repo = 'rlucca2014/Projetos_AI'
        subjects = {'repo:' + repo + ':ref:refs/heads/main', 'repo:rlucca2014@53150532/Projetos_AI@1456605658:ref:refs/heads/main'}
        if claims['repository'] != repo or claims['ref'] != 'refs/heads/main' or claims['sub'] not in subjects or str(claims['repository_id']) != '1456605658' or str(claims['repository_owner_id']) != '53150532':
            return None
        if claims['workflow_ref'] != repo + '/.github/workflows/hotel-backup.yml@refs/heads/main' or claims['event_name'] not in ('schedule', 'workflow_dispatch'):
            return None
        return claims
    except Exception:
        return None
