from dataclasses import dataclass
from pathlib import Path
import os

@dataclass(frozen=True)
class Settings:
    db_path: Path = Path('data/revenuepilot.sqlite')
    operator_key: str = ''
    webhook_secret: str = ''
    brand: str = 'NextGen Tech Solutions Demo'

    @classmethod
    def from_env(cls):
        return cls(Path(os.getenv('RP_DB_PATH','data/revenuepilot.sqlite')),
                   os.getenv('RP_OPERATOR_KEY',''), os.getenv('RP_WEBHOOK_SECRET',''),
                   os.getenv('RP_BRAND','NextGen Tech Solutions Demo'))

    @property
    def operator_ready(self):
        return len(self.operator_key)>=32 and not self.operator_key.startswith('REPLACE_')

    @property
    def webhook_ready(self):
        return len(self.webhook_secret)>=32 and not self.webhook_secret.startswith('REPLACE_')

    def validate(self):
        if not 2 <= len(self.brand) <= 100: raise ValueError('Invalid brand')
