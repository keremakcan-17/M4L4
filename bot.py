import discord
from discord.ext import commands, tasks as background_tasks
import json
import os
from datetime import datetime, timedelta
from config import TOKEN

# ==== Ayarlar ====
DATA_FILE = "tasks.json"

# ==== Yardımcı Fonksiyonlar ====
def load_tasks():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_tasks():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, ensure_ascii=False, indent=4)


# 🟨 1. Arka plan görevleri ve hatırlatma sistemi için
# ==== Intents ====
intents = discord.Intents.default()
intents.messages = True
intents.message_content = True  # 🟨 Gerekli: komutları okuyabilmek için

# ==== Bot ====
bot = commands.Bot(command_prefix='!', intents=intents)
tasks = load_tasks()  # 🟨 JSON üzerinden görevleri yükle

# ==== Arka Plan Görevi: Deadline Kontrolü ====
@background_tasks.loop(minutes=1)  # 🟨 Her dakika çalışacak
async def check_deadlines():
    now = datetime.now()
    for user_id, task_list in tasks.items():
        user = await bot.fetch_user(int(user_id))
        for task in task_list:
            if task.get('done'):
                continue
            deadline_str = task.get('deadline')
            if deadline_str:
                deadline = datetime.fromisoformat(deadline_str)
                # 🟨 Son 10 dakika kaldıysa hatırlatma gönder
                if 0 <= (deadline - now).total_seconds() <= 600:
                    await user.send(
                        f"⏰ Görev yaklaşıyor: `{task['content']}`\n"
                        f"Son tarih: {deadline.strftime('%Y-%m-%d %H:%M')}"
                    )

# ==== Bot Olayları ====
@bot.event
async def on_ready():
    print(f'{bot.user} olarak giriş yapıldı.')
    check_deadlines.start()  # 🟨 Arka plan döngüsünü başlat

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        await ctx.send("❌ Bilinmeyen komut. Komut listesini görmek için `!info` yazın.")
    else:
        await ctx.send("⚠️ Bir hata oluştu. Konsolu kontrol edin.")
        raise error

# ==== Görev Komutu ====
@bot.command(help="Görevleri yönetir. Kullanım: !task [add/remove/list/done]")
async def task(ctx, action=None, *, content=None):
    user_id = str(ctx.author.id)
    if user_id not in tasks:
        tasks[user_id] = []

    # --- Görev ekle ---
    if action == 'add':
        if not content:
            return await ctx.send("⚠️ Lütfen görev açıklaması girin.")
        # 🟨 Deadline ekleme desteği
        if '|deadline=' in content:
            content_text, deadline_text = content.split('|deadline=')
            content_text = content_text.strip()
            try:
                deadline = datetime.fromisoformat(deadline_text.strip())
            except ValueError:
                return await ctx.send("❌ Tarih formatı geçersiz. Örnek: 2025-10-10T15:30")
        else:
            content_text = content
            deadline = None

        task_id = len(tasks[user_id]) + 1
        task_data = {'id': task_id, 'content': content_text, 'done': False}
        if deadline:
            task_data['deadline'] = deadline.isoformat()  # 🟨 Deadline kaydı
        tasks[user_id].append(task_data)
        save_tasks()
        await ctx.send(f'✅ Görev eklendi: `{content_text}` (ID: {task_id})')

    # --- Görev sil ---
    elif action == 'remove':
        if not content or not content.isdigit():
            return await ctx.send("⚠️ Lütfen silmek için geçerli bir görev ID girin.")
        task_id = int(content)
        task_list = tasks[user_id]
        task_to_remove = next((t for t in task_list if t['id'] == task_id), None)
        if task_to_remove:
            task_list.remove(task_to_remove)
            save_tasks()
            await ctx.send(f'🗑️ ID {task_id} olan görev kaldırıldı.')
        else:
            await ctx.send(f'❌ ID {task_id} olan görev bulunamadı.')

    # --- Görev tamamla ---
    elif action == 'done':
        if not content or not content.isdigit():
            return await ctx.send("⚠️ Lütfen tamamlamak için görev ID girin.")
        task_id = int(content)
        task_list = tasks[user_id]
        task_to_mark = next((t for t in task_list if t['id'] == task_id), None)
        if task_to_mark:
            task_to_mark['done'] = True
            save_tasks()
            await ctx.send(f'🎯 Görev tamamlandı: `{task_to_mark["content"]}`')
        else:
            await ctx.send(f'❌ ID {task_id} olan görev bulunamadı.')

    # --- Görevleri listele ---
    elif action == 'list':
        task_list = tasks[user_id]
        if task_list:
            embed = discord.Embed(title=f"{ctx.author.name} - Görev Listesi", color=0x00ff99)
            for task in task_list:
                status = "✅ Tamamlandı" if task["done"] else "🕓 Devam ediyor"
                deadline_str = f"\nSon Tarih: {task['deadline']}" if task.get('deadline') else ""
                embed.add_field(name=f"ID: {task['id']}", value=f"{task['content']} — {status}{deadline_str}", inline=False)
        else:
            embed = discord.Embed(description="Hiç göreviniz bulunmuyor.", color=0xff0000)
        await ctx.send(embed=embed)

    else:
        await ctx.send("ℹ️ Geçersiz eylem. Kullanım: `!task add/remove/list/done`")

# ==== Yardım Komutu ====
@bot.command(help="Komut listesini gösterir.")
async def info(ctx):
    response = (
        "**📘 Komutlar:**\n"
        "`!task add [görev açıklaması] |deadline=YYYY-MM-DDTHH:MM` → Yeni görev ekler.\n"
        "`!task remove [görev ID]` → Görevi kaldırır.\n"
        "`!task list` → Görev listesini gösterir.\n"
        "`!task done [görev ID]` → Görevi tamamlandı olarak işaretler.\n"
        "`!info` → Bu yardım mesajını gösterir."
    )
    await ctx.send(response)
# Botu token ile çalıştır
bot.run(TOKEN)
