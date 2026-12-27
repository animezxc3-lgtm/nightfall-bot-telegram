from bot.core.router import router, CommandContext
from bot.services.rp_service import ALL_RP_COMMANDS, handle_rp
from bot.services.relationship_service import get_partner_id, get_display_name
from bot.utils.vk_helpers import send_message, user_mention
from bot.core import database as db
import random

def _register():
    for cmd in ALL_RP_COMMANDS:
        def make(c):
            def h(ctx: CommandContext):
                body, photo = handle_rp(c, ctx.user_id, ctx.args or ctx.text, get_partner_id, get_display_name)
                if body:
                    send_message(ctx.vk, ctx.peer_id, f"{user_mention(ctx.user_id, get_display_name(ctx.user_id) or 'Пользователь')} {body}", attachment=photo)
                    try:
                        from bot.services.task_service import event as task_event, notify_task_rewards
                        awarded = task_event(ctx.user_id, "rp", amount=1, peer_id=ctx.peer_id)
                        notify_task_rewards(ctx.vk, ctx.peer_id, ctx.user_id, awarded)
                    except Exception:
                        pass
            return h
        router.command(cmd)(make(cmd))

_register()

_pending_rp_upload: dict[int, str] = {}

@router.command("рп добавить", admin_level=6)
def cmd_rp_add(ctx: CommandContext):
    command=(ctx.args or "").strip().lower()
    if command not in ALL_RP_COMMANDS:
        return send_message(ctx.vk,ctx.peer_id,"Укажи существующую RP-команду. Например: лл рп добавить обнять")
    _pending_rp_upload[ctx.user_id]=command
    return send_message(ctx.vk,ctx.peer_id,f"Теперь отправь фото, GIF или видео для RP-команды «{command}».")

def try_collect_rp_photo(user_id:int,peer_id:int,msg,vk)->bool:
    command=_pending_rp_upload.get(user_id)
    if not command: return False
    attachments=getattr(msg,"attachments",[]) or []
    media=None
    for item in attachments:
        typ=item.get('type')
        if typ=='photo': media='telegram-file-id:'+item.get('photo',{}).get('file_id','')
        elif typ=='animation': media='telegram-animation-id:'+item.get('animation',{}).get('file_id','')
        elif typ=='video': media='telegram-animation-id:'+item.get('video',{}).get('file_id','')
    if not media or media.endswith(':'): return False
    with db.db_cursor(commit=True) as (_,cur):
        cur.execute("INSERT OR IGNORE INTO rp_photos(command,attachment,photo_id,owner_id,synced_at) VALUES(?,?,?,?,datetime('now'))",(command,media,random.randint(1,2_000_000_000),user_id))
    _pending_rp_upload.pop(user_id,None)
    send_message(vk,peer_id,f"Медиа добавлено для RP-команды «{command}».")
    return True
