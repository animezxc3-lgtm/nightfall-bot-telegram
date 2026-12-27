from __future__ import annotations
import logging,re,html
from typing import Any,Optional
log=logging.getLogger(__name__)
def send_message(vk:Any,peer_id:int,message:str,*,keyboard=None,attachment=None,disable_mentions=True,random_id=0):
    try: return vk.messages.send(peer_id=peer_id,message=message,keyboard=keyboard,attachment=attachment)
    except Exception as e: log.warning('Telegram send failed chat=%s: %s',peer_id,e); return None
def edit_message(vk:Any,peer_id:int,conversation_message_id:int,message:str,*,keyboard=None,attachment=None,message_id=None):
    try:
        vk.messages.edit(peer_id=peer_id,conversation_message_id=conversation_message_id,message_id=message_id,message=message,keyboard=keyboard,attachment=attachment); return True
    except Exception as e: log.warning('Telegram edit failed: %s',e); return False
def user_mention(user_id:int,name='пользователь')->str: return f'[id{user_id}|{name}]'
def parse_target_id(text:str)->Optional[int]:
    if not text:return None
    for pat in (r'\[id(\d+)\|',r'(?:@)?id(\d+)',r'(?:tg://user\?id=)(\d+)',r'(?<!\d)(\d{3,15})(?!\d)'):
        m=re.search(pat,text,re.I)
        if m:return int(m.group(1))
    return None
def get_user_name(vk:Any,user_id:int,fallback='Участник')->str:
    try:
        x=vk.users.get(user_ids=user_id)[0]
        return (x.get('first_name','')+' '+x.get('last_name','')).strip() or x.get('username') or fallback
    except Exception:return fallback
