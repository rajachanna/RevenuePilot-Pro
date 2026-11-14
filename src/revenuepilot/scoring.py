"""Explainable deterministic score — NOT a trained AI or calibrated conversion prediction."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Score:
    points: int
    tier: str
    reasons: tuple[str,...]

def lead_score(*, need, budget_usd, urgency, source, company, consent_contact):
    points=0
    reasons=[]
    signals={'automation':17,'integration':16,'crm':12,'ai agent':16,'dashboard':10,'trading':9}
    matches=[(value,word) for word,value in signals.items() if word in need.casefold()]
    if matches:
        value,word=max(matches)
        points+=value;reasons.append(f'+{value}: mentioned {word}')
    if len(need.strip())>=30:
        points+=10;reasons.append('+10: detailed inquiry')
    if budget_usd is not None:
        val=25 if budget_usd>=5000 else 17 if budget_usd>=1500 else 9 if budget_usd>=500 else 0
        if val: points+=val;reasons.append(f'+{val}: disclosed budget')
    if urgency in {'this_week','this_month'}:
        val=22 if urgency=='this_week' else 13
        points+=val;reasons.append(f'+{val}: requested timeframe')
    if len(company.strip())>=3:
        points+=8;reasons.append('+8: company named')
    if source in {'referral','inbound_form'}:
        points+=10;reasons.append('+10: inbound/referral lead')
    if not consent_contact:
        points=min(points,19)
        reasons.append('No contact permission: prioritization capped; do not send outreach')
    points=min(100,max(0,points))
    return Score(points,'HIGH' if points>=70 else 'MEDIUM' if points>=40 else 'LOW',tuple(reasons))
