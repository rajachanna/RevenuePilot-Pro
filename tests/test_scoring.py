from revenuepilot.scoring import lead_score

BASE={'need':'Basic website inquiry', 'budget_usd':None, 'urgency':'unspecified',
      'source':'other','company':'','consent_contact':True}

def test_score_range():
    assert 0<=lead_score(**BASE).points<=100

def test_high_value_disclosed_budget():
    low=lead_score(**BASE)
    high=lead_score(**(BASE|{'budget_usd':9000}))
    assert high.points>low.points

def test_referrals_are_ranked_higher():
    assert lead_score(**(BASE|{'source':'referral'})).points>lead_score(**BASE).points

def test_consent_cap():
    s=lead_score(need='We need automation and crm integration for a company urgently',budget_usd=500000,
                 urgency='this_week',source='referral',company='Big Company',consent_contact=False)
    assert s.points<=19 and s.tier=='LOW'

def test_descriptive_reasons():
    s=lead_score(**(BASE|{'need':'I need integration for sales automation and dashboard reporting'}))
    assert s.reasons and any('mentioned' in reason for reason in s.reasons)

def test_max_keyword_single_signal():
    one=lead_score(**(BASE|{'need':'automation'}))
    many=lead_score(**(BASE|{'need':'automation integration crm ai agent'}))
    assert many.points-one.points<=10

def test_urgency_signal():
    a=lead_score(**(BASE|{'urgency':'this_month'}))
    b=lead_score(**(BASE|{'urgency':'this_week'}))
    assert b.points>a.points

def test_company_signal():
    assert lead_score(**(BASE|{'company':'Acme'})).points>lead_score(**BASE).points
