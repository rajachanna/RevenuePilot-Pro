"""Operator-only local CRM API and signed, opt-in inbound form endpoint.

No email sending, scraping, speculative sales figures, or vendor CRM integrations.
"""
from datetime import datetime,timezone
from hmac import compare_digest
from hashlib import sha256
from pathlib import Path
from io import StringIO
import hmac,csv,json,re

from fastapi import FastAPI,Depends,File,UploadFile,Header,HTTPException,Request
from fastapi.responses import FileResponse,Response
from pydantic import ValidationError

from . import __version__
from .config import Settings
from .models import LeadIn,Stage,MoveStage,DraftRequest,DraftDecision,TaskIn
from .store import Store,Conflict,Missing

MAX_CSV_BYTES=200_000
MAX_CSV_ROWS=250


def csv_safe(value):
    text=str(value if value is not None else '')
    # Mitigate spreadsheet formula injection even after leading whitespace.
    if text.lstrip().startswith(('=','+','-','@','\t','\r')):
        return "'"+text
    return text


def create_app(settings:Settings|None=None):
    settings=settings or Settings.from_env()
    settings.validate()
    app=FastAPI(title='RevenuePilot Pro — Sales CRM',version=__version__,
        description='Local, explainable scoring and human-approved outreach. No external CRM or email sending.')
    store=None
    def get_store():
        nonlocal store
        if store is None:store=Store(settings)
        return store

    def operator(x_operator_key:str|None=Header(default=None)):
        if not settings.operator_ready or x_operator_key is None or not compare_digest(settings.operator_key,x_operator_key):
            raise HTTPException(401,'Invalid operator key')

    def call(fn,*args,**kwargs):
        try:return fn(*args,**kwargs)
        except Missing as exc:raise HTTPException(404,str(exc).strip("'")) from exc
        except Conflict as exc:raise HTTPException(409,str(exc)) from exc
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc

    @app.get('/',include_in_schema=False)
    def home():return FileResponse(Path(__file__).parent/'static'/'index.html')

    @app.get('/health')
    def health():return {'version':__version__,'ready':True,'mode':'LOCAL_PROTOTYPE',
                         'inbound_webhook':'CONFIGURED_NOT_PROVIDER_VERIFIED' if settings.webhook_ready else 'DISABLED'}

    @app.get('/api/metrics',dependencies=[Depends(operator)])
    def metrics():return get_store().metrics()

    @app.post('/api/leads',status_code=201,dependencies=[Depends(operator)])
    def add(item:LeadIn):return call(get_store().add_lead,item)[0]

    @app.get('/api/leads',dependencies=[Depends(operator)])
    def leads(stage:Stage|None=None):return {'leads':get_store().leads(stage)}

    @app.get('/api/leads/{lead_id}',dependencies=[Depends(operator)])
    def get(lead_id:str):return call(get_store().get_lead,lead_id)

    @app.post('/api/leads/{lead_id}/stage',dependencies=[Depends(operator)])
    def stage(lead_id:str,req:MoveStage):return call(get_store().stage,lead_id,req.stage,req.note)

    @app.post('/api/leads/{lead_id}/drafts',dependencies=[Depends(operator)])
    def draft(lead_id:str,req:DraftRequest):return call(get_store().draft,lead_id,req.purpose)

    @app.get('/api/drafts',dependencies=[Depends(operator)])
    def drafts():return {'drafts':get_store().drafts(),'sending':'NOT_IMPLEMENTED'}

    @app.post('/api/drafts/{draft_id}/review',dependencies=[Depends(operator)])
    def decide(draft_id:str,req:DraftDecision):return call(get_store().review,draft_id,req.approved,req.note)

    @app.post('/api/leads/{lead_id}/tasks',dependencies=[Depends(operator)])
    def task(lead_id:str,req:TaskIn):return call(get_store().create_task,lead_id,req.title,req.due_at)

    @app.get('/api/tasks',dependencies=[Depends(operator)])
    def tasks(due_only:bool=False):return {'tasks':get_store().tasks(due_only)}

    @app.post('/api/tasks/{task_id}/complete',dependencies=[Depends(operator)])
    def complete(task_id:str):return call(get_store().complete,task_id)

    @app.get('/api/audit',dependencies=[Depends(operator)])
    def audit():return {'events':get_store().audit()}

    @app.post('/api/import/csv',dependencies=[Depends(operator)])
    async def import_csv(file:UploadFile=File(...)):
        data=await file.read(MAX_CSV_BYTES+1)
        if len(data)>MAX_CSV_BYTES:raise HTTPException(413,'CSV file exceeds 200 KB')
        try:txt=data.decode('utf-8-sig')
        except UnicodeDecodeError as exc:raise HTTPException(422,'CSV must use UTF-8') from exc
        reader=csv.DictReader(StringIO(txt))
        keys={'name','email','company','need','budget_usd','urgency','source','consent_contact'}
        if reader.fieldnames is None or not {'name','email','need'}.issubset(reader.fieldnames):
            raise HTTPException(422,'CSV requires name,email,need headers')
        if len(reader.fieldnames)>30:raise HTTPException(422,'Too many CSV columns')
        count=dup=invalid=0; errors=[]
        for idx,row in enumerate(reader,2):
            if idx>MAX_CSV_ROWS+1:raise HTTPException(413,'CSV exceeds 250 data rows')
            try:
                if None in row:raise ValueError('Too many fields')
                raw={k:(row.get(k) or '') for k in keys if k in row}
                raw['source']=raw.get('source') or 'csv'
                raw['urgency']=raw.get('urgency') or 'unspecified'
                raw['consent_contact']=str(raw.get('consent_contact','false')).strip().lower() in {'1','true','yes'}
                raw['budget_usd']=None if not raw.get('budget_usd') else int(raw['budget_usd'])
                lead=LeadIn.model_validate(raw)
                get_store().add_lead(lead)
                count+=1
            except Conflict:dup+=1
            except (ValidationError,ValueError) as exc:
                invalid+=1
                if len(errors)<12:errors.append(f'Row {idx}: invalid fields')
        return {'imported':count,'duplicates':dup,'invalid':invalid,'errors':errors,
                'note':'Records stored locally; consent assumed false unless explicitly provided.'}

    @app.get('/api/export/leads.csv',dependencies=[Depends(operator)])
    def export_csv():
        buf=StringIO();cols=['id','name','email','company','need','budget_usd',
                              'urgency','source','consent_contact','stage','score','tier','created_at']
        writer=csv.writer(buf);writer.writerow(cols)
        for lead in get_store().leads():
            writer.writerow([csv_safe(lead.get(k)) for k in cols])
        return Response(buf.getvalue(),media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition':'attachment; filename="revenuepilot-leads.csv"'})

    @app.post('/webhook/lead')
    async def incoming(request:Request):
        # Operator secret is NOT sent to inbound websites. Independent HMAC auth.
        if not settings.webhook_ready:raise HTTPException(503,'Inbound lead webhook not configured')
        body=await request.body()
        if len(body)>10_000:raise HTTPException(413,'Payload too large')
        signature=request.headers.get('X-RP-Signature','')
        stamp=request.headers.get('X-RP-Timestamp','')
        event=request.headers.get('X-RP-Event-ID','')
        if not re.fullmatch(r'[0-9a-f]{64}',signature) or not re.fullmatch(r'[0-9]{10,12}',stamp) or not re.fullmatch(r'[A-Za-z0-9_-]{8,100}',event):
            raise HTTPException(403,'Invalid signed webhook headers')
        if abs(datetime.now(timezone.utc).timestamp()-int(stamp))>300:
            raise HTTPException(403,'Stale signed request')
        expected=hmac.new(settings.webhook_secret.encode(),stamp.encode()+b'.'+body,sha256).hexdigest()
        if not compare_digest(expected,signature):raise HTTPException(403,'Invalid signature')
        try:
            payload=json.loads(body)
            payload['source']='inbound_form'
            lead=LeadIn.model_validate(payload)
        except (ValueError,TypeError,KeyError,ValidationError) as exc:
            raise HTTPException(422,'Invalid lead payload') from exc
        lead,created=call(get_store().add_lead,lead,event)
        # No personal details returned to public webhook caller.
        return {'accepted':True,'created':created,'event_id':event}

    return app

app=create_app()
