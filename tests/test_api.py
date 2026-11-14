from datetime import datetime, timezone, timedelta
from io import BytesIO
from fastapi.testclient import TestClient
from revenuepilot.api import create_app,csv_safe
from revenuepilot.config import Settings
from .conftest import H


def add(c,lead):
    r=c.post('/api/leads',json=lead,headers=H)
    assert r.status_code==201,r.text
    return r.json()


def test_health(fixture):
    c,_=fixture
    r=c.get('/health')
    assert r.status_code==200 and r.json()['mode']=='LOCAL_PROTOTYPE'


def test_dashboard_available(fixture):
    c,_=fixture
    r=c.get('/')
    assert r.status_code==200 and 'RevenuePilot' in r.text


def test_private_routes_require_key(fixture):
    c,_=fixture
    for p in ['/api/leads','/api/drafts','/api/tasks','/api/metrics','/api/audit','/api/export/leads.csv']:
        assert c.get(p).status_code==401
        assert c.get(p,headers={'X-Operator-Key':'wrong'}).status_code==401


def test_unconfigured_key_stays_locked(tmp_path):
    c=TestClient(create_app(Settings(db_path=tmp_path/'locked.sqlite',operator_key='REPLACE_ME')))
    assert c.get('/api/metrics',headers={'X-Operator-Key':'REPLACE_ME'}).status_code==401


def test_create_and_metrics(fixture,lead):
    c,_=fixture;item=add(c,lead)
    assert item['email']=='alex@example.test'
    assert item['tier']=='HIGH' and item['reasons']
    m=c.get('/api/metrics',headers=H).json()
    assert m['leads_total']==1 and m['revenue_usd'] is None


def test_duplicate_email_casefold(fixture,lead):
    c,_=fixture;add(c,lead)
    lead['email']='ALEX@EXAMPLE.TEST'
    assert c.post('/api/leads',json=lead,headers=H).status_code==409


def test_bad_email_rejected(fixture,lead):
    c,_=fixture;lead['email']='not-an-email'
    assert c.post('/api/leads',json=lead,headers=H).status_code==422


def test_extra_fields_rejected(fixture,lead):
    c,_=fixture;lead['secret_field']='unexpected'
    assert c.post('/api/leads',json=lead,headers=H).status_code==422


def test_list_and_filter(fixture,lead):
    c,_=fixture;item=add(c,lead)
    assert c.get('/api/leads',headers=H).json()['leads'][0]['id']==item['id']
    assert c.get('/api/leads?stage=qualified',headers=H).json()['leads']==[]


def test_valid_stage_progression(fixture,lead):
    c,_=fixture;item=add(c,lead)
    for stage in ['qualified','contacted','meeting','won']:
        r=c.post(f'/api/leads/{item["id"]}/stage',headers=H,json={'stage':stage})
        assert r.status_code==200,r.text
    assert c.get('/api/metrics',headers=H).json()['by_stage']['won']==1


def test_invalid_stage_progression(fixture,lead):
    c,_=fixture;item=add(c,lead)
    assert c.post(f'/api/leads/{item["id"]}/stage',headers=H,json={'stage':'won'}).status_code==409


def test_unfound_lead_404(fixture):
    c,_=fixture
    assert c.get('/api/leads/nonexistent',headers=H).status_code==404


def test_no_consent_no_draft(fixture,lead):
    c,_=fixture;lead['consent_contact']=False
    item=add(c,lead)
    assert item['score']<=19
    assert c.post(f'/api/leads/{item["id"]}/drafts',json={'purpose':'introduction'},headers=H).status_code==409


def test_draft_approval_never_sends(fixture,lead):
    c,_=fixture;item=add(c,lead)
    r=c.post(f'/api/leads/{item["id"]}/drafts',json={'purpose':'introduction'},headers=H)
    assert r.status_code==200
    draft=r.json();assert draft['status']=='pending_review' and 'Hi Alex' in draft['body']
    result=c.post(f'/api/drafts/{draft["id"]}/review',json={'approved':True},headers=H)
    assert result.status_code==200 and result.json()['status']=='approved'
    assert c.get('/api/drafts',headers=H).json()['sending']=='NOT_IMPLEMENTED'


def test_repeated_draft_review_conflict(fixture,lead):
    c,_=fixture;item=add(c,lead)
    draft=c.post(f'/api/leads/{item["id"]}/drafts',json={'purpose':'follow_up'},headers=H).json()
    assert c.post(f'/api/drafts/{draft["id"]}/review',json={'approved':False},headers=H).status_code==200
    assert c.post(f'/api/drafts/{draft["id"]}/review',json={'approved':True},headers=H).status_code==409


def test_closed_lead_has_no_new_drafts(fixture,lead):
    c,_=fixture;item=add(c,lead)
    c.post(f'/api/leads/{item["id"]}/stage',json={'stage':'lost'},headers=H)
    assert c.post(f'/api/leads/{item["id"]}/drafts',json={'purpose':'meeting'},headers=H).status_code==409


def test_followup_task_lifecycle(fixture,lead):
    c,_=fixture;item=add(c,lead)
    due=(datetime.now(timezone.utc)-timedelta(minutes=2)).isoformat()
    t=c.post(f'/api/leads/{item["id"]}/tasks',json={'title':'Follow up with demo','due_at':due},headers=H)
    assert t.status_code==200,t.text
    tid=t.json()['id']
    assert c.get('/api/metrics',headers=H).json()['tasks_due']==1
    assert len(c.get('/api/tasks?due_only=true',headers=H).json()['tasks'])==1
    assert c.post(f'/api/tasks/{tid}/complete',headers=H).status_code==200
    assert c.get('/api/metrics',headers=H).json()['tasks_due']==0


def test_task_requires_timezone(fixture,lead):
    c,_=fixture;item=add(c,lead)
    assert c.post(f'/api/leads/{item["id"]}/tasks',json={
        'title':'Follow up','due_at':'2026-11-14T12:00:00'},headers=H).status_code==422


def test_audit_without_contact_data(fixture,lead):
    c,_=fixture;add(c,lead)
    events=c.get('/api/audit',headers=H).json()['events']
    assert events and 'alex@example.test' not in str(events)


def test_csv_import_and_duplicates(fixture):
    c,_=fixture
    txt=('name,email,company,need,budget_usd,urgency,source,consent_contact\n'
        'Alex Morgan,alex@example.test,Demo Corp,Need CRM sales automation,2000,this_month,csv,true\n'
        'Alex Morgan,alex@example.test,Demo Corp,Need CRM sales automation,2000,this_month,csv,true\n'
        'Bad,bad,Demo Corp,Need some work,3000,unspecified,csv,false\n')
    r=c.post('/api/import/csv',headers=H,files={'file':('sample.csv',txt,'text/csv')})
    assert r.status_code==200,r.text
    assert r.json()['imported']==1 and r.json()['duplicates']==1 and r.json()['invalid']==1


def test_csv_requires_columns(fixture):
    c,_=fixture
    r=c.post('/api/import/csv',headers=H,files={'file':('bad.csv','hello,world\na,b\n','text/csv')})
    assert r.status_code==422


def test_csv_size_limit(fixture):
    c,_=fixture
    r=c.post('/api/import/csv',headers=H,files={'file':('big.csv','z'*200100,'text/csv')})
    assert r.status_code==413


def test_csv_export_formula_guard(fixture,lead):
    c,_=fixture;lead['name']='=DANGEROUS FORMULA';add(c,lead)
    export=c.get('/api/export/leads.csv',headers=H)
    assert export.status_code==200 and "'=DANGEROUS" in export.text
    assert csv_safe(' +A1').startswith("'")


def test_metrics_do_not_fabricate_revenue(fixture):
    c,_=fixture
    m=c.get('/api/metrics',headers=H).json()
    assert m['revenue_usd'] is None and m['leads_total']==0
