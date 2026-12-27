import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast
from dotenv import load_dotenv
BASE_DIR=Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR/'.env')
def _int(name, default=0):
    try: return int(os.getenv(name, str(default)))
    except (TypeError,ValueError): return default
def _ids(name):
    vals=[]
    for x in os.getenv(name,'').split(','):
        x=x.strip()
        if x:
            try: vals.append(int(x))
            except ValueError: pass
    return tuple(vals)
@dataclass(frozen=True,slots=True)
class Settings:
    token:str
    creator_id:int
    group_id:int=0
    log_level:str='INFO'
    applications_peer_id:int=0
    main_chats:tuple[int,...]=()
    anarchy_chat:int=0
    casino_chat:int=0
    citadel_chat:int=0
    control_chat:int=0
    pin_community_link:str=''
    pin_rules_link:str=''
    pin_casino_link:str=''
    pin_anarchy_link:str=''
    rp_albums:dict=field(default_factory=lambda: {x: 1 for x in ('обнять','поцеловать','пожать руку','погладить','ущипнуть','укусить','дать пять','пнуть','положить в дурку','уснуть','разбудить','накормить','подарить')})
    @property
    def extra_chats(self): return tuple(x for x in (self.anarchy_chat,self.casino_chat) if x)
    @property
    def admin_chats(self): return tuple(x for x in (self.citadel_chat,self.control_chat,self.applications_peer_id) if x)
    @property
    def all_bot_chats(self): return self.main_chats+self.extra_chats+self.admin_chats
    @property
    def data_dir(self): return BASE_DIR/'data'
    @property
    def db_path(self): return self.data_dir/'bot.db'
    @property
    def logs_dir(self): return BASE_DIR/'logs'
def load_settings():
    token=os.getenv('BOT_TOKEN','').strip()
    if not token or token.startswith('PASTE_'): raise RuntimeError('Заполни BOT_TOKEN в .env')
    creator=_int('CREATOR_ID')
    if creator<=0: raise RuntimeError('Заполни числовой CREATOR_ID в .env')
    return Settings(token=token,creator_id=creator,group_id=_int('BOT_ID', int(token.split(':',1)[0]) if ':' in token and token.split(':',1)[0].isdigit() else 0),log_level=os.getenv('LOG_LEVEL','INFO').upper(),
      applications_peer_id=_int('APPLICATIONS_CHAT_ID'), main_chats=_ids('MAIN_CHAT_IDS'),
      anarchy_chat=_int('ANARCHY_CHAT_ID'),casino_chat=_int('CASINO_CHAT_ID'),
      citadel_chat=_int('CITADEL_CHAT_ID'),control_chat=_int('CONTROL_CHAT_ID'),
      pin_community_link=os.getenv('PROJECT_LINK',''),pin_rules_link=os.getenv('RULES_LINK',''),
      pin_casino_link=os.getenv('CASINO_INVITE_LINK',''),pin_anarchy_link=os.getenv('ANARCHY_INVITE_LINK',''))
_settings=None
def get_settings():
    global _settings
    if _settings is None: _settings=load_settings()
    return _settings
class _Proxy:
    def __getattr__(self,k): return getattr(get_settings(),k)
settings=cast(Settings,_Proxy())
