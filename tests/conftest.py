from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from revenuepilot.api import create_app
from revenuepilot.config import Settings

KEY='test-only-operator-key-1234567890-abcdef'
WEB='test-only-independent-webhook-secret-12345678'
H={'X-Operator-Key':KEY}

@pytest.fixture
def fixture(tmp_path:Path):
    config=Settings(db_path=tmp_path/'test.sqlite',operator_key=KEY,webhook_secret=WEB,brand='Demo Sales Studio')
    return TestClient(create_app(config)),config

@pytest.fixture
def lead():
    return {'name':'Alex Morgan','email':'alex@example.test','company':'Northstar Co',
            'need':'Need a CRM integration and automation dashboard for lead handling',
            'budget_usd':5000,'urgency':'this_week','source':'referral','consent_contact':True}
