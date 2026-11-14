from typing import Literal
import re
from pydantic import BaseModel, ConfigDict, Field, field_validator

Stage=Literal['new','qualified','contacted','meeting','won','lost']
Source=Literal['website','inbound_form','referral','fiverr','upwork','linkedin','csv','other']
Urgency=Literal['unspecified','this_week','this_month','later']
class LeadIn(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=2,max_length=100)
    email:str=Field(min_length=5,max_length=254)
    company:str=Field(default='',max_length=120)
    need:str=Field(min_length=5,max_length=1000)
    budget_usd:int|None=Field(default=None,ge=0,le=100_000_000)
    urgency:Urgency='unspecified'
    source:Source='other'
    consent_contact:bool=False

    @field_validator('name','company','need')
    @classmethod
    def clean_text(cls,v):
        return ' '.join(v.split())

    @field_validator('email')
    @classmethod
    def clean_email(cls,v):
        v=v.strip().casefold()
        if not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,24}",v):
            raise ValueError('Invalid email')
        return v

class MoveStage(BaseModel):
    stage:Stage
    note:str=Field(default='',max_length=300)
class DraftRequest(BaseModel):
    purpose:Literal['introduction','meeting','follow_up']='introduction'
class DraftDecision(BaseModel):
    approved:bool
    note:str=Field(default='',max_length=300)
class TaskIn(BaseModel):
    due_at:str=Field(min_length=20,max_length=40)
    title:str=Field(min_length=4,max_length=180)
