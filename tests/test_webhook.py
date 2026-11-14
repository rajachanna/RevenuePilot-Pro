from datetime import datetime,timezone,timedelta
from hashlib import sha256
import hmac,json
from fastapi.testclient import TestClient
from revenuepilot.api import create_app
from revenuepilot.config import Settings
from .conftest import WEB,H


def signed(c,payload,stamp=None,event='FORM_12345678',secret=WEB):
    data=json.dumps(payload).encode()
    stamp=str(stamp or int(datetime.now(timezone.utc).timestamp()))
    sig=hmac.new(secret.encode(),stamp.encode()+b'.'+data,sha256).hexdigest()
    return c.post('/webhook/lead',content=data,headers={
        'X-RP-Timestamp':stamp,'X-RP-Signature':sig,'X-RP-Event-ID':event,
        'Content-Type':'application/json'})


def test_webhook_valid_signed_event(fixture,lead):
    c,_=fixture
    r=signed(c,lead)
    assert r.status_code==200,r.text
    assert r.json()['accepted'] and r.json()['created']
    assert c.get('/api/metrics',headers=H).json()['leads_total']==1


def test_webhook_retry_idempotent(fixture,lead):
    c,_=fixture
    assert signed(c,lead).json()['created']
    assert not signed(c,lead).json()['created']
    assert c.get('/api/metrics',headers=H).json()['leads_total']==1


def test_unsigned_webhook_is_blocked(fixture,lead):
    c,_=fixture
    assert c.post('/webhook/lead',json=lead).status_code==403


def test_wrong_signature_is_blocked(fixture,lead):
    c,_=fixture
    assert signed(c,lead,secret='incorrect-secret-12345678912345678').status_code==403


def test_expired_timestamp_is_blocked(fixture,lead):
    c,_=fixture
    old=int((datetime.now(timezone.utc)-timedelta(minutes=8)).timestamp())
    assert signed(c,lead,stamp=old).status_code==403


def test_invalid_event_identifier(fixture,lead):
    c,_=fixture
    assert signed(c,lead,event='../bad').status_code==403


def test_inbound_source_forced(fixture,lead):
    c,_=fixture
    assert signed(c,lead).status_code==200
    item=c.get('/api/leads',headers=H).json()['leads'][0]
    assert item['source']=='inbound_form'


def test_webhook_disabled_without_secret(tmp_path,lead):
    c=TestClient(create_app(Settings(db_path=tmp_path/'x.sqlite')))
    assert c.post('/webhook/lead',json=lead).status_code==503


def test_malformed_signed_payload_rejected(fixture,lead):
    c,_=fixture
    lead.pop('email')
    assert signed(c,lead).status_code==422


def test_modified_payload_cannot_use_signature(fixture,lead):
    c,_=fixture
    stamp=str(int(datetime.now(timezone.utc).timestamp()))
    original=json.dumps(lead).encode()
    sig=hmac.new(WEB.encode(),stamp.encode()+b'.'+original,sha256).hexdigest()
    lead['budget_usd']=999999
    new=json.dumps(lead).encode()
    r=c.post('/webhook/lead',content=new,headers={'X-RP-Timestamp':stamp,
         'X-RP-Signature':sig,'X-RP-Event-ID':'FORM_12345678'})
    assert r.status_code==403
