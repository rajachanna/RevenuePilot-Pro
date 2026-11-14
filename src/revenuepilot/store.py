"""Atomic SQLite CRM operations, approved draft workflow, tasks and audit trail."""
from contextlib import contextmanager
from datetime import datetime,timezone,timedelta
from pathlib import Path
from uuid import uuid4
import sqlite3,json
from .scoring import lead_score

class Conflict(ValueError): pass
class Missing(KeyError): pass

def utcnow(): return datetime.now(timezone.utc).isoformat()

def parse_utc(s):
    try: v=datetime.fromisoformat(s)
    except (TypeError,ValueError) as e: raise ValueError('Invalid ISO-8601 datetime') from e
    if not v.tzinfo: raise ValueError('Timezone required')
    return v.astimezone(timezone.utc)

ALLOWED={'new':{'qualified','lost'},'qualified':{'contacted','meeting','lost'},
         'contacted':{'meeting','lost'},'meeting':{'won','lost','contacted'},
         'won':set(),'lost':{'qualified'}}

class Store:
    def __init__(self,settings):
        self.settings=settings;settings.validate()
        Path(settings.db_path).parent.mkdir(parents=True,exist_ok=True)
        with self.conn() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS leads (
              id TEXT PRIMARY KEY,name TEXT NOT NULL,email TEXT NOT NULL UNIQUE,
              company TEXT NOT NULL,need TEXT NOT NULL,budget_usd INTEGER,
              urgency TEXT NOT NULL,source TEXT NOT NULL,consent_contact INTEGER NOT NULL,
              stage TEXT NOT NULL,score INTEGER NOT NULL,tier TEXT NOT NULL,
              reasons_json TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS drafts (
              id TEXT PRIMARY KEY,lead_id TEXT NOT NULL REFERENCES leads(id),purpose TEXT NOT NULL,
              subject TEXT NOT NULL,body TEXT NOT NULL,status TEXT NOT NULL,
              reviewer_note TEXT NOT NULL,created_at TEXT NOT NULL,reviewed_at TEXT);
            CREATE TABLE IF NOT EXISTS tasks (
              id TEXT PRIMARY KEY,lead_id TEXT NOT NULL REFERENCES leads(id),title TEXT NOT NULL,
              due_at TEXT NOT NULL,status TEXT NOT NULL,created_at TEXT NOT NULL,completed_at TEXT);
            CREATE INDEX IF NOT EXISTS idx_due ON tasks(status,due_at);
            CREATE TABLE IF NOT EXISTS audit (
              id INTEGER PRIMARY KEY AUTOINCREMENT,entity TEXT NOT NULL,
              entity_id TEXT NOT NULL,action TEXT NOT NULL,meta_json TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events (
              event_id TEXT PRIMARY KEY,lead_id TEXT NOT NULL REFERENCES leads(id),created_at TEXT NOT NULL);
            ''')

    @contextmanager
    def conn(self):
        c=sqlite3.connect(str(self.settings.db_path),timeout=15,isolation_level=None)
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA busy_timeout=15000')
        c.execute('PRAGMA foreign_keys=ON')
        try: yield c
        finally: c.close()

    @staticmethod
    def audit_insert(c,entity,id_,action,meta=None):
        # No names, emails, contact details, full messages in audit metadata.
        c.execute('INSERT INTO audit(entity,entity_id,action,meta_json,created_at) VALUES (?,?,?,?,?)',
                  (entity,id_,action,json.dumps(meta or {}),utcnow()))

    @staticmethod
    def as_lead(r):
        d=dict(r);d['consent_contact']=bool(d['consent_contact']);d['reasons']=json.loads(d.pop('reasons_json'))
        return d

    def get_lead(self,id_):
        with self.conn() as c: r=c.execute('SELECT * FROM leads WHERE id=?',(id_,)).fetchone()
        if not r: raise Missing('Lead not found')
        return self.as_lead(r)

    def add_lead(self,item,event_id=None):
        s=lead_score(need=item.need,budget_usd=item.budget_usd,urgency=item.urgency,
                     source=item.source,company=item.company,consent_contact=item.consent_contact)
        id_=uuid4().hex;t=utcnow()
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if event_id:
                existing=c.execute('SELECT lead_id FROM events WHERE event_id=?',(event_id,)).fetchone()
                if existing:
                    c.execute('COMMIT');return self.get_lead(existing['lead_id']),False
            try:
                c.execute('''INSERT INTO leads VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                          (id_,item.name,item.email,item.company,item.need,item.budget_usd,
                           item.urgency,item.source,int(item.consent_contact),'new',s.points,s.tier,
                           json.dumps(s.reasons),t,t))
            except sqlite3.IntegrityError as e:
                c.execute('ROLLBACK');raise Conflict('A lead with that email already exists') from e
            if event_id:
                c.execute('INSERT INTO events VALUES(?,?,?)',(event_id,id_,t))
            self.audit_insert(c,'lead',id_,'created',{'source':item.source,'score':s.points})
            c.execute('COMMIT')
        return self.get_lead(id_),True

    def leads(self,stage=None):
        with self.conn() as c:
            if stage:
                rows=c.execute('SELECT * FROM leads WHERE stage=? ORDER BY score DESC,created_at DESC LIMIT 500',(stage,)).fetchall()
            else:
                rows=c.execute('SELECT * FROM leads ORDER BY score DESC,created_at DESC LIMIT 500').fetchall()
        return [self.as_lead(r) for r in rows]

    def stage(self,id_,new,note=''):
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            r=c.execute('SELECT stage FROM leads WHERE id=?',(id_,)).fetchone()
            if not r:
                c.execute('ROLLBACK');raise Missing('Lead not found')
            if new not in ALLOWED[r['stage']]:
                c.execute('ROLLBACK');raise Conflict(f'Invalid pipeline transition: {r["stage"]} to {new}')
            c.execute('UPDATE leads SET stage=?,updated_at=? WHERE id=?',(new,utcnow(),id_))
            self.audit_insert(c,'lead',id_,'stage_changed',{'from':r['stage'],'to':new,'note_provided':bool(note)})
            c.execute('COMMIT')
        return self.get_lead(id_)

    def draft(self,lead_id,purpose):
        lead=self.get_lead(lead_id)
        if not lead['consent_contact']: raise Conflict('Contact permission not recorded; draft blocked')
        if lead['stage'] in {'lost','won'}: raise Conflict('Closed lead cannot receive draft')
        name=lead['name'].split()[0]
        b=self.settings.brand
        templates={
            'introduction':('Following up on your project inquiry',
              f'Hi {name},\n\nThanks for your project inquiry. Could you share your goals and preferred time for a short call?\n\nBest,\n{b}'),
            'meeting':('Planning our discovery meeting',
              f'Hi {name},\n\nWould you be available for a short discovery call to clarify requirements and next steps?\n\nBest,\n{b}'),
            'follow_up':('Checking in on our discussion',
              f'Hi {name},\n\nChecking whether you would like to continue discussing your project. Happy to follow up when convenient.\n\nBest,\n{b}')}
        subject,body=templates[purpose];id_=uuid4().hex
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute("INSERT INTO drafts VALUES(?,?,?,?,?,'pending_review','',?,NULL)",
                      (id_,lead_id,purpose,subject,body,utcnow()))
            self.audit_insert(c,'draft',id_,'created',{'lead_id':lead_id,'purpose':purpose})
            c.execute('COMMIT')
        return self.get_draft(id_)

    def get_draft(self,id_):
        with self.conn() as c: r=c.execute('SELECT * FROM drafts WHERE id=?',(id_,)).fetchone()
        if not r: raise Missing('Draft not found')
        return dict(r)

    def drafts(self):
        with self.conn() as c: rows=c.execute('SELECT * FROM drafts ORDER BY created_at DESC LIMIT 200').fetchall()
        return [dict(r) for r in rows]

    def review(self,id_,approve,note=''):
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            draft=c.execute('SELECT lead_id,status FROM drafts WHERE id=?',(id_,)).fetchone()
            if not draft:
                c.execute('ROLLBACK');raise Missing('Draft not found')
            if draft['status']!='pending_review':
                c.execute('ROLLBACK');raise Conflict('Draft already reviewed')
            if approve:
                lead=c.execute('SELECT consent_contact,stage FROM leads WHERE id=?',(draft['lead_id'],)).fetchone()
                if not lead['consent_contact'] or lead['stage'] in {'won','lost'}:
                    c.execute('ROLLBACK');raise Conflict('Cannot approve; consent unavailable or lead closed')
            status='approved' if approve else 'rejected'
            c.execute('UPDATE drafts SET status=?,reviewer_note=?,reviewed_at=? WHERE id=?',
                      (status,note,utcnow(),id_))
            self.audit_insert(c,'draft',id_,'reviewed',{'decision':status})
            c.execute('COMMIT')
        return self.get_draft(id_)

    def create_task(self,lead_id,title,due_at):
        self.get_lead(lead_id)
        dt=parse_utc(due_at)
        if dt>datetime.now(timezone.utc)+timedelta(days=366):raise ValueError('Task due date beyond one year')
        id_=uuid4().hex
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute("INSERT INTO tasks VALUES(?,?,?,?,'pending',?,NULL)",
                      (id_,lead_id,title,dt.isoformat(),utcnow()))
            self.audit_insert(c,'task',id_,'created',{'lead_id':lead_id})
            c.execute('COMMIT')
        return self.get_task(id_)

    def get_task(self,id_):
        with self.conn() as c:r=c.execute('SELECT * FROM tasks WHERE id=?',(id_,)).fetchone()
        if not r:raise Missing('Task not found')
        return dict(r)

    def tasks(self,due=False):
        with self.conn() as c:
            if due:rows=c.execute("SELECT * FROM tasks WHERE status='pending' AND due_at<=? ORDER BY due_at ASC LIMIT 200",(utcnow(),)).fetchall()
            else:rows=c.execute('SELECT * FROM tasks ORDER BY due_at ASC LIMIT 200').fetchall()
        return [dict(r) for r in rows]

    def complete(self,id_):
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            r=c.execute("UPDATE tasks SET status='completed',completed_at=? WHERE id=? AND status='pending'",(utcnow(),id_))
            if not r.rowcount:
                c.execute('ROLLBACK');raise Conflict('Task not found or already completed')
            self.audit_insert(c,'task',id_,'completed')
            c.execute('COMMIT')
        return self.get_task(id_)

    def metrics(self):
        with self.conn() as c:
            stage={r['stage']:r['n'] for r in c.execute('SELECT stage,count(*) AS n FROM leads GROUP BY stage')}
            tiers={r['tier']:r['n'] for r in c.execute('SELECT tier,count(*) AS n FROM leads GROUP BY tier')}
            drafts=c.execute("SELECT count(*) FROM drafts WHERE status='pending_review'").fetchone()[0]
            due=c.execute("SELECT count(*) FROM tasks WHERE status='pending' AND due_at<=?",(utcnow(),)).fetchone()[0]
        return {'leads_total':sum(stage.values()),'by_stage':stage,'by_tier':tiers,
                'drafts_to_review':drafts,'tasks_due':due,'revenue_usd':None,
                'note':'Local CRM counts only; no verified sales or conversion claims.'}

    def audit(self):
        with self.conn() as c:rows=c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 200').fetchall()
        return [dict(r) for r in rows]
