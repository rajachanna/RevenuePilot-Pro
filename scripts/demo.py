"""One-command synthetic CRM workflow. No live customers or provider access.
Run: python scripts/demo.py (after pip install -e '.[dev]')
"""
from datetime import datetime,timedelta,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from revenuepilot.api import create_app
from revenuepilot.config import Settings

KEY='revenuepilot-synthetic-demo-key-123456789'
H={'X-Operator-Key':KEY}

def assert_ok(response,code=200):
    assert response.status_code==code,(response.status_code,response.text)
    return response.json()

def main():
    with TemporaryDirectory(prefix='revenuepilot-demo-') as d:
        app=create_app(Settings(db_path=Path(d)/'sales.sqlite',operator_key=KEY,brand='NextGen Demo Studio'))
        c=TestClient(app)
        print('RevenuePilot Pro — ISOLATED SYNTHETIC WORKFLOW (not real customer data)')
        assert_ok(c.get('/health'))
        lead=assert_ok(c.post('/api/leads',headers=H,json={
            'name':'Alex Example','email':'alex@example.test','company':'Demo Business',
            'need':'Looking for an AI agent and CRM integration to automate lead handling',
            'budget_usd':4200,'urgency':'this_week','source':'referral','consent_contact':True,
        }),201)
        print('Lead received:',lead['id'],'score:',lead['score'],'tier:',lead['tier'])
        duplicate=c.post('/api/leads',headers=H,json={
            'name':'Alex Example','email':'ALEX@example.test','company':'Demo Business',
            'need':'Looking for an AI agent and CRM integration to automate lead handling',
            'budget_usd':4200,'urgency':'this_week','source':'referral','consent_contact':True,
        })
        assert duplicate.status_code==409
        print('Duplicate email rejected: HTTP',duplicate.status_code)
        assert_ok(c.post(f'/api/leads/{lead["id"]}/stage',headers=H,json={'stage':'qualified'}))
        draft=assert_ok(c.post(f'/api/leads/{lead["id"]}/drafts',headers=H,json={'purpose':'meeting'}))
        assert draft['status']=='pending_review'
        print('Draft generated:',draft['subject'],'— not sent')
        approved=assert_ok(c.post(f'/api/drafts/{draft["id"]}/review',headers=H,json={'approved':True}))
        assert approved['status']=='approved'
        print('Human approved email draft; NO EMAIL HAS BEEN SENT')
        due=(datetime.now(timezone.utc)+timedelta(hours=4)).isoformat()
        task=assert_ok(c.post(f'/api/leads/{lead["id"]}/tasks',headers=H,json={
            'title':'Review approved email and contact customer','due_at':due}))
        print('Follow-up task created:',task['id'])
        metrics=assert_ok(c.get('/api/metrics',headers=H))
        print('Pipeline summary:',metrics)
        assert metrics['revenue_usd'] is None
        assert 'alex@example.test' not in str(assert_ok(c.get('/api/audit',headers=H)))
        print('PASS — deterministic lead scoring, safe approval, follow-up and local audit')

if __name__=='__main__':main()
