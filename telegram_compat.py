"""Synchronous Telegram Bot API compatibility surface for the original VK handlers.
Only the API methods used by the source project are implemented here.
"""
from __future__ import annotations
import json, re, html, requests

class TelegramAPIError(RuntimeError): pass

class _Endpoint:
    def __init__(self, owner): self.owner=owner
    def __getattr__(self, name):
        def call(**kwargs): return self.owner.call(name, **kwargs)
        return call

class TelegramCompat:
    def __init__(self, token):
        self.token=token
        self.base=f'https://api.telegram.org/bot{token}/'
        self.messages=_Endpoint(self)
        self.users=_Endpoint(self)
        self.sent={}
        self.callback_map={}
        self.callback_seq=0
    def _html(self, text):
        text=html.escape(str(text or ''),quote=False)
        text=re.sub(r'\[id(\d+)\|([^\]]+)\]',lambda m:f'<a href="tg://user?id={m.group(1)}">{m.group(2)}</a>',text)
        text=re.sub(r'\[(https?://[^|\]]+)\|([^\]]+)\]',lambda m:f'<a href="{html.escape(m.group(1),quote=True)}">{m.group(2)}</a>',text)
        return text
    def _keyboard(self, raw):
        if not raw: return None
        if isinstance(raw,str):
            try: raw=json.loads(raw)
            except Exception: return None
        rows=[]
        for row in (raw or {}).get('buttons',[]):
            out=[]
            for b in row:
                a=b.get('action',{})
                if a.get('type')!='callback': continue
                
                self.callback_seq += 1
                key=f'cb{self.callback_seq:x}'
                self.callback_map[key]=a.get('payload','{}')
                out.append({'text':a.get('label','Открыть'),'callback_data':key})
            if out: rows.append(out)
        return {'inline_keyboard':rows} if rows else None
    def call(self, method, **kw):
        if method=='send':
            chat=kw['peer_id']; text=self._html(kw.get('message',''))
            markup=self._keyboard(kw.get('keyboard'))
            attachment=kw.get('attachment')
            if attachment and str(attachment).startswith('telegram-video-id:'):
                r=self._post('sendVideo',{'chat_id':chat,'video':str(attachment).split(':',1)[1],'caption':text,'parse_mode':'HTML','reply_markup':json.dumps(markup) if markup else None})
            elif attachment and str(attachment).startswith('telegram-animation-id:'):
                r=self._post('sendAnimation',{'chat_id':chat,'animation':str(attachment).split(':',1)[1],'caption':text,'parse_mode':'HTML','reply_markup':json.dumps(markup) if markup else None})
            elif attachment and all(x.startswith('telegram-file-id:') for x in str(attachment).split(',')):
                files=[x.split(':',1)[1] for x in str(attachment).split(',') if x]
                if len(files)==1:
                    r=self._post('sendPhoto',{'chat_id':chat,'photo':files[0],'caption':text,'parse_mode':'HTML','reply_markup':json.dumps(markup) if markup else None})
                else:
                    media=[{'type':'photo','media':fid,**({'caption':text,'parse_mode':'HTML'} if i==0 else {})} for i,fid in enumerate(files[:10])]
                    rlist=self._post('sendMediaGroup',{'chat_id':chat,'media':json.dumps(media)})
                    r=rlist[-1]
                    if markup: self._post('sendMessage',{'chat_id':chat,'text':'Действия:','reply_markup':json.dumps(markup)})
            else:
                if attachment:
                    text += '\n\n[Медиа из VK не переносится автоматически: требуется загрузить файл в Telegram.]'
                r=self._post('sendMessage',{'chat_id':chat,'text':text or ' ','parse_mode':'HTML','reply_markup':json.dumps(markup) if markup else None,'disable_web_page_preview':True})
            mid=r.get('message_id'); self.sent[mid]={'chat_id':chat,'message_id':mid,'text':text}
            return mid
        if method=='edit':
            chat=kw['peer_id']; mid=kw.get('message_id') or kw.get('conversation_message_id')
            if not mid: raise TelegramAPIError('Не найден ID сообщения для редактирования')
            return self._post('editMessageText',{'chat_id':chat,'message_id':mid,'text':self._html(kw.get('message','')) or ' ','parse_mode':'HTML','reply_markup':json.dumps(self._keyboard(kw.get('keyboard'))) if kw.get('keyboard') else None})
        if method=='getById':
            mid=kw.get('message_ids')
            data=self.sent.get(int(mid),{})
            return {'items':[{'id':int(mid),'conversation_message_id':int(mid),'from_id':0,'text':data.get('text','')} ] if data else []}
        if method=='getConversationMembers':
            chat=kw['peer_id']; admins=self._post('getChatAdministrators',{'chat_id':chat})
            items=[]
            for x in admins:
                u=x.get('user',{}); items.append({'member_id':u.get('id'),'is_admin':True,'is_owner':x.get('status')=='creator'})
            return {'items':items,'count':self._post('getChatMemberCount',{'chat_id':chat}),'complete':False}
        if method=='removeChatUser':
            # Original handlers pass VK's chat_id = peer_id - 2,000,000,000.
            chat=int(kw['chat_id'])+2_000_000_000
            return self._post('banChatMember',{'chat_id':chat,'user_id':kw['user_id']})
        if method=='getConversationsById':
            ids=kw.get('peer_ids')
            if isinstance(ids,str): ids=[int(x) for x in ids.split(',') if x.strip()]
            elif isinstance(ids,int): ids=[ids]
            out=[]
            for chat in ids or []:
                try:
                    x=self._post('getChat',{'chat_id':chat})
                    pin=x.get('pinned_message')
                    out.append({'peer':{'id':chat},'chat_settings':{'title':x.get('title'),'pinned_message':({'id':pin.get('message_id'),'conversation_message_id':pin.get('message_id'),'from_id':pin.get('from',{}).get('id'),'text':pin.get('text','')} if pin else None)}})
                except Exception: pass
            return {'items':out}
        if method=='pin':
            return self._post('pinChatMessage',{'chat_id':kw['peer_id'],'message_id':kw.get('conversation_message_id') or kw.get('message_id'),'disable_notification':True})
        if method=='sendMessageEventAnswer': return {'ok':True}
        if method=='get':
            ids=kw.get('user_ids') or kw.get('user_id')
            if isinstance(ids,(list,tuple)): ids=ids[0]
            x=self._post('getChat',{'chat_id':int(ids)})
            return [{'first_name':x.get('first_name') or x.get('title',''),'last_name':x.get('last_name',''),'username':x.get('username','')}]
        raise TelegramAPIError(f'Unsupported compatibility method: {method}')
    def callback_payload(self, key):
        return self.callback_map.get(key, '{}')
    def _post(self, method, data):
        data={k:v for k,v in data.items() if v is not None}
        try: r=requests.post(self.base+method,data=data,timeout=25)
        except requests.RequestException as e: raise TelegramAPIError(str(e)) from e
        try: payload=r.json()
        except Exception: raise TelegramAPIError(f'Telegram returned HTTP {r.status_code}')
        if not payload.get('ok'): raise TelegramAPIError(payload.get('description','Telegram API error'))
        return payload.get('result')
