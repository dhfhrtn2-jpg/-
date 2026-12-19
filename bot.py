"""논산부대 레이더섭 디스코드 봇 + 홈페이지 (한 파일, Flask + threading, Render Web Service용)."""
import os
import re
import time
import threading
from collections import defaultdict, deque
from datetime import timedelta

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask

# ============================================================
# 설정
# ============================================================
TOKEN = os.getenv("DISCORD_TOKEN")                       # 토큰은 환경변수로만 받음 (코드에 직접 쓰지 말 것)
LOG_CHANNEL_ID = 1583675094939471893                      # 진급 공지 채널
LEADER_ID = 1455819736079405068                           # 공지 맨 아래에 멘션할 최고 지도자
VERIFY_ROBLOX = os.getenv("VERIFY_ROBLOX", "true").lower() != "false"
SYNC_GROUP_ROLES = os.getenv("SYNC_GROUP_ROLES", "true").lower() != "false"
WEB_PORT = int(os.getenv("PORT", "5000"))

# 6~9급 / 3~5급 묶음 역할 (서버에 없으면 자동으로 건너뜀)
GROUP_ROLES = {**{n: "[6 ~ 9급] 하급병사" for n in range(6, 10)},
               **{n: "[3 ~ 5급] 중급병사" for n in range(3, 6)}}

PREFIX_RE = re.compile(r"^\s*\[[^\]]*\]\s*")       # "[3급] " 같은 접두사
ROBLOX_NAME_RE = re.compile(r"[A-Za-z0-9_]{3,20}")

AUTO_TIMEOUT = timedelta(hours=1)
SPAM_COUNT, SPAM_SECONDS = 5, 6     # 6초 안에 5개 이상 → 도배
DUP_COUNT, DUP_SECONDS = 3, 15      # 15초 안에 같은 말 3번 → 도배

# ※ 시작용 목록입니다. 오탐/미탐이 있으면 자유롭게 추가·삭제하세요.
BAD_WORDS = ["시발", "씨발", "씨팔", "시팔", "ㅅㅂ", "ㅆㅂ", "병신", "ㅂㅅ", "개새끼", "개색기", "좆",
             "존나", "ㅈㄴ", "지랄", "ㅈㄹ", "느금", "니애미", "니미럴", "썅", "미친놈", "미친년", "엠창"]
SEXUAL_WORDS = ["섹스", "섹드립", "야동", "포르노", "딸딸이", "딸치", "자위", "따먹", "강간",
                "성관계", "조건만남", "오르가즘", "꼴려", "빨아줘", "몸캠", "보빨"]
ALLOWED = ["시발점", "자위대", "자위권", "발기인"]   # 단어에 섞여 있어도 허용할 말
EN_BAD = re.compile(r"\b(fuck\w*|shit\w*|bitch\w*|asshole)\b", re.I)
EN_SEX = re.compile(r"\b(sex|porn\w*|pussy)\b", re.I)
SYMBOLS = re.compile(r"[^0-9a-zA-Zㄱ-ㅎㅏ-ㅣ가-힣\s]")
UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}

# ============================================================
# Flask 홈페이지
# ============================================================
web = Flask(__name__)

HOME_PAGE = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>논산부대 레이더섭</title>
<meta name="description" content="로블록스 논산부대 레이더섭 공식 홈페이지">
<style>
:root{--paper:#e8e3d0;--ink:#26301f;--olive:#4a5a35;--line:#bdb695;--blip:#c8451b}
*{box-sizing:border-box;margin:0}
body{background:var(--paper);color:var(--ink);font:17px/1.75 "Pretendard","Noto Sans KR","Malgun Gothic","Apple SD Gothic Neo",sans-serif}
.wrap{max-width:920px;margin:0 auto;padding:0 22px}
header{border-bottom:2px solid var(--ink)}
header .wrap{display:flex;justify-content:space-between;align-items:center;padding-top:14px;padding-bottom:14px;font-weight:800}
header nav a{color:var(--ink);margin-left:18px;font-weight:600;text-decoration:none}
header nav a:hover,header nav a:focus-visible{text-decoration:underline}
.hero .wrap{display:grid;grid-template-columns:1.2fr 1fr;gap:36px;align-items:center;padding-top:56px;padding-bottom:56px}
h1{font-size:clamp(2.4rem,7vw,4.4rem);line-height:1.1;font-weight:900;letter-spacing:-.03em}
.hero p{margin-top:18px;max-width:30em;color:var(--olive)}
.btns{margin-top:26px;display:flex;gap:12px;flex-wrap:wrap}
.btn{display:inline-block;padding:10px 20px;border:2px solid var(--ink);color:var(--ink);font-weight:700;text-decoration:none}
.btn.main{background:var(--ink);color:var(--paper)}
.btn:hover,.btn:focus-visible{background:var(--blip);border-color:var(--blip);color:#fff}
.scope{width:100%;max-width:340px;justify-self:center;aspect-ratio:1;border-radius:50%;background:
 radial-gradient(circle,var(--blip) 0 4px,transparent 5px) 68% 30%/100% 100% no-repeat,
 repeating-radial-gradient(circle,transparent 0 38px,rgba(232,227,208,.28) 39px 40px),
 linear-gradient(rgba(232,227,208,.28),rgba(232,227,208,.28)) center/1px 100% no-repeat,
 linear-gradient(rgba(232,227,208,.28),rgba(232,227,208,.28)) center/100% 1px no-repeat,var(--ink);
 position:relative;overflow:hidden;border:6px solid var(--olive)}
.scope::after{content:"";position:absolute;inset:0;background:conic-gradient(from 0deg,rgba(168,196,120,.65),transparent 22%);animation:sweep 5s linear infinite}
@keyframes sweep{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce){.scope::after{animation:none}}
section{border-top:2px solid var(--ink);padding:46px 0}
section .wrap{display:grid;grid-template-columns:200px 1fr;gap:28px}
h2{font-size:1.5rem;font-weight:800;line-height:1.3}
section p+p{margin-top:12px}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line)}
th{font-weight:700;color:var(--olive)}
footer{border-top:2px solid var(--ink);padding:24px 0;color:var(--olive);font-size:.9rem}
@media (max-width:720px){.hero .wrap,section .wrap{grid-template-columns:1fr}.scope{max-width:240px;justify-self:start}}
</style>
</head>
<body>
<header><div class="wrap"><span>논산부대</span>
<nav><a href="#unit">논산부대</a><a href="#radar">레이더</a><a href="#ranks">계급</a></nav></div></header>

<main>
<div class="hero"><div class="wrap">
<div>
<h1>논산부대<br>레이더섭</h1>
<p>로블록스 논산부대의 레이더 서버 공식 홈페이지입니다. 소개와 계급 체계를 확인하고 함께하세요.</p>
<div class="btns">
<a class="btn main" href="https://discord.gg/">디스코드 참여</a>
<a class="btn" href="https://www.roblox.com/groups/">로블록스 그룹</a>
</div>
</div>
<div class="scope" role="img" aria-label="레이더 화면"></div>
</div></div>

<section id="unit"><div class="wrap">
<h2>로블록스<br>논산부대</h2>
<div>
<p>논산부대는 로블록스에서 활동하는 커뮤니티입니다. 계급과 질서를 바탕으로 운영되며, 대원들은 서로 존중하는 분위기에서 함께 플레이하고 성장합니다.</p>
<p>규칙을 지키고 활동으로 신뢰를 쌓는 것이 논산부대의 기본입니다.</p>
</div></div></section>

<section id="radar"><div class="wrap">
<h2>레이더</h2>
<div>
<p>레이더는 논산부대의 레이더섭에서 활동하는 대원을 부르는 이름입니다. 대원은 낮은 계급부터 시작해 활동과 성과에 따라 1급까지 진급합니다.</p>
<p>진급은 관리자의 확인을 거쳐 디스코드 진급 채널에 공개되며, 서버 닉네임은 <b>[계급] 로블록스 닉네임</b> 형식으로 표시됩니다.</p>
</div></div></section>

<section id="ranks"><div class="wrap">
<h2>계급 체계</h2>
<table>
<tr><th>계급</th><th>구분</th></tr>
<tr><td>레이더 1급 · 2급</td><td>상위 계급</td></tr>
<tr><td>레이더 3급 · 4급 · 5급</td><td>중급병사</td></tr>
<tr><td>레이더 6급 · 7급 · 8급 · 9급</td><td>하급병사</td></tr>
</table>
</div></section>
</main>

<footer><div class="wrap">© 논산부대 레이더섭</div></footer>
</body>
</html>"""


@web.route("/")
def home():
    return HOME_PAGE


@web.route("/health")
def health():
    return "ok"


def run_flask():
    web.run(host="0.0.0.0", port=WEB_PORT, debug=False, use_reloader=False)


# ============================================================
# 디스코드 봇
# ============================================================
intents = discord.Intents.default()
intents.message_content = True   # ?mute 등 접두사 명령어 + 자동 제재
intents.members = True           # 멤버 조회 / 닉네임 / 역할
bot = commands.Bot(command_prefix="?", intents=intents, help_command=None)


@bot.event
async def on_ready():
    try:
        await bot.tree.sync()
    except Exception as e:
        print(f"⚠️ 명령어 동기화 실패: {e}")
    print(f"✅ 로그인 완료: {bot.user} ({bot.user.id})")


# ---------- 로블록스 닉네임 확인 ----------
class RobloxError(Exception):
    pass


def find_role(guild: discord.Guild, name: str):
    key = name.replace(" ", "")
    return next((r for r in guild.roles if r.name.replace(" ", "") == key), None)


async def lookup_roblox(name: str):
    """존재하는 로블록스 닉이면 정식 표기를, 아니면 None 을 반환."""
    if not ROBLOX_NAME_RE.fullmatch(name):
        return None
    if not VERIFY_ROBLOX:
        return name
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as s:
            async with s.post("https://users.roblox.com/v1/usernames/users",
                              json={"usernames": [name], "excludeBannedUsers": False}) as r:
                if r.status != 200:
                    raise RobloxError
                data = await r.json()
    except (aiohttp.ClientError, TimeoutError):
        raise RobloxError
    return data["data"][0]["name"] if data.get("data") else None


class NickModal(discord.ui.Modal, title="로블록스 닉네임 입력"):
    nick = discord.ui.TextInput(label="로블록스 닉네임", min_length=3, max_length=20)

    def __init__(self, target, reason, rank):
        super().__init__()
        self.target, self.reason, self.rank = target, reason, rank

    async def on_submit(self, itx: discord.Interaction):
        await itx.response.defer(ephemeral=True)
        try:
            name = await lookup_roblox(self.nick.value.strip())
        except RobloxError:
            return await itx.followup.send("로블록스 확인에 실패했습니다. 잠시 후 다시 시도해주세요.", ephemeral=True)
        if name is None:
            return await itx.followup.send("존재하지 않는 로블록스 닉네임입니다. 다시 /진급 을 실행해주세요.", ephemeral=True)
        await apply_promotion(itx, self.target, self.reason, self.rank, name)


class AskNick(discord.ui.View):
    def __init__(self, target, reason, rank):
        super().__init__(timeout=300)
        self.target, self.reason, self.rank = target, reason, rank

    @discord.ui.button(label="로블록스 닉 입력", style=discord.ButtonStyle.primary)
    async def ask(self, itx: discord.Interaction, _):
        await itx.response.send_modal(NickModal(self.target, self.reason, self.rank))


async def apply_promotion(itx: discord.Interaction, member: discord.Member, reason: str, rank: int, rname: str):
    guild, why = itx.guild, f"진급 처리 (실행자: {itx.user.display_name})"
    rank_roles = {n: find_role(guild, f"{n}급 레이더") for n in range(1, 10)}
    if rank_roles[rank] is None:
        return await itx.followup.send(f"`{rank}급 레이더` 역할을 찾을 수 없습니다.", ephemeral=True)

    add = [rank_roles[rank]]
    remove = [r for n, r in rank_roles.items() if r and n != rank and r in member.roles]
    if SYNC_GROUP_ROLES:
        groups = {g: find_role(guild, g) for g in set(GROUP_ROLES.values())}
        want = groups.get(GROUP_ROLES.get(rank))
        if want:
            add.append(want)
        remove += [r for r in groups.values() if r and r != want and r in member.roles]

    notes = []
    try:
        if remove:
            await member.remove_roles(*remove, reason=why)
        await member.add_roles(*add, reason=why)
    except discord.Forbidden:
        return await itx.followup.send(
            "역할 변경 권한이 없습니다. 서버 설정 → 역할에서 **봇 역할을 레이더 역할들보다 위로** 올려주세요.", ephemeral=True)
    try:
        await member.edit(nick=f"[{rank}급] {rname}", reason=why)
    except discord.Forbidden:
        notes.append("닉네임은 바꾸지 못했습니다 (서버장이거나 봇보다 높은 역할).")

    ch = bot.get_channel(LOG_CHANNEL_ID) or await bot.fetch_channel(LOG_CHANNEL_ID)
    await ch.send(
        f"작성자 : {itx.user.mention}\n대상자 : {member.mention}\n진급 사유 : {reason}\n"
        f"배치 계급 : 레이더 {rank}급\n\n<@{LEADER_ID}>",
        allowed_mentions=discord.AllowedMentions(users=True, roles=False, everyone=False))
    await itx.followup.send("\n".join([f"✅ {member.mention} → 레이더 {rank}급 진급 완료", *notes]), ephemeral=True)


@bot.tree.command(name="진급", description="레이더 진급 처리 (관리자 전용)")
@app_commands.describe(대상="진급시킬 유저", 사유="진급 사유", 계급="배치할 레이더 계급")
@app_commands.choices(계급=[app_commands.Choice(name=f"{n}급", value=n) for n in range(9, 0, -1)])
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def promote(itx: discord.Interaction, 대상: discord.Member, 사유: str, 계급: app_commands.Choice[int]):
    if not itx.user.guild_permissions.administrator:
        return await itx.response.send_message("관리자만 사용할 수 있습니다.", ephemeral=True)
    await itx.response.defer(ephemeral=True)

    base = PREFIX_RE.sub("", 대상.display_name).strip()
    try:
        name = await lookup_roblox(base)
    except RobloxError:
        return await itx.followup.send("로블록스 확인에 실패했습니다. 잠시 후 다시 시도해주세요.", ephemeral=True)
    if name is None:  # 닉네임이 로블록스 닉이 아님 → 직접 입력받기
        return await itx.followup.send(
            f"{대상.mention} 님의 닉네임 `{base}` 은(는) 로블록스 닉네임이 아닙니다.\n**로블록스 닉을 입력하세요.**",
            view=AskNick(대상, 사유, 계급.value), ephemeral=True)
    await apply_promotion(itx, 대상, 사유, 계급.value, name)


# ---------- 자동 제재 / 관리 명령어 ----------
def parse_duration(text: str):
    m = re.fullmatch(r"(\d+)([smhdw])", text.strip().lower())
    if not m:
        return None
    try:
        td = timedelta(seconds=int(m[1]) * UNITS[m[2]])
    except OverflowError:
        return None
    return td if timedelta(seconds=1) <= td <= timedelta(days=28) else None


def fmt_duration(td: timedelta) -> str:
    s, parts = int(td.total_seconds()), []
    for n, unit in ((86400, "일"), (3600, "시간"), (60, "분"), (1, "초")):
        if s >= n:
            parts.append(f"{s // n}{unit}")
            s %= n
    return " ".join(parts)


def detect_words(text: str):
    t = text.lower()
    for a in ALLOWED:
        t = t.replace(a, "")
    squashed = SYMBOLS.sub("", t)          # "시.발" → "시발"
    if any(w in squashed for w in BAD_WORDS) or EN_BAD.search(t):
        return "욕설"
    if any(w in squashed for w in SEXUAL_WORDS) or EN_SEX.search(t):
        return "성적 발언"
    return None


def can_act(ctx, target) -> bool:
    if not isinstance(target, discord.Member):
        return True
    if target.id == ctx.author.id or target == ctx.guild.owner:
        return False
    return ctx.author == ctx.guild.owner or target.top_role < ctx.author.top_role


message_history = defaultdict(lambda: deque(maxlen=10))


async def punish(m: discord.Message, why: str, msgs):
    message_history.pop((m.guild.id, m.author.id), None)
    for x in msgs:
        try:
            await x.delete()
        except discord.HTTPException:
            pass
    try:
        await m.author.timeout(AUTO_TIMEOUT, reason=f"자동 제재: {why}")
    except discord.HTTPException:
        return
    await m.channel.send(f"{m.author.mention} 님이 **{why}**(으)로 1시간 타임아웃 되었습니다.", delete_after=10)


@bot.event
async def on_message(m: discord.Message):
    if m.author.bot or not m.guild or not isinstance(m.author, discord.Member):
        return await bot.process_commands(m)

    p = m.author.guild_permissions
    if not (p.administrator or p.manage_messages):
        why = detect_words(m.content)
        if why:
            await punish(m, why, [m])
            return await bot.process_commands(m)

        now, key = time.monotonic(), (m.guild.id, m.author.id)
        h = message_history[key]
        h.append((now, m.content.strip().lower(), m))
        recent = [x for x in h if now - x[0] <= SPAM_SECONDS]
        dups = [x for x in h if now - x[0] <= DUP_SECONDS and x[1] and x[1] == h[-1][1]]
        if len(recent) >= SPAM_COUNT:
            await punish(m, "도배", [x[2] for x in recent])
        elif len(dups) >= DUP_COUNT:
            await punish(m, "도배", [x[2] for x in dups])

    await bot.process_commands(m)


@bot.command(name="mute")
@commands.guild_only()
@commands.has_permissions(moderate_members=True)
async def mute(ctx, member: discord.Member, duration: str):
    td = parse_duration(duration)
    if td is None:
        return await ctx.send("시간 형식: `30m`, `1h`, `1d` (최대 28일)")
    if not can_act(ctx, member):
        return await ctx.send("해당 유저는 처벌할 수 없습니다.")
    try:
        await member.timeout(td, reason=f"{ctx.author.display_name} 님이 실행한 뮤트 ({fmt_duration(td)})")
    except discord.Forbidden:
        return await ctx.send("봇 권한이 부족합니다. (봇 역할을 위로 올려주세요)")
    await ctx.send(f"{member.mention} 님을 {fmt_duration(td)} 동안 타임아웃했습니다.")


@bot.command(name="ban")
@commands.guild_only()
@commands.has_permissions(ban_members=True)
async def ban(ctx, user: discord.User, *, reason: str = "사유 없음"):
    member = ctx.guild.get_member(user.id)
    if member and not can_act(ctx, member):
        return await ctx.send("해당 유저는 처벌할 수 없습니다.")
    try:
        await ctx.guild.ban(user, reason=f"{reason} (실행자: {ctx.author.display_name})")
    except discord.Forbidden:
        return await ctx.send("봇 권한이 부족합니다. (봇 역할을 위로 올려주세요)")
    await ctx.send(f"{user} 님을 차단했습니다. 사유: {reason}")


@bot.command(name="purge")
@commands.guild_only()
@commands.has_permissions(manage_messages=True)
async def purge(ctx, amount: int):
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    await ctx.channel.purge(limit=max(1, min(amount, 1000)))   # 아무 말 없이 삭제


@bot.event
async def on_command_error(ctx, error):
    if ctx.command and ctx.command.name == "purge":
        return
    if isinstance(error, (commands.MissingPermissions, commands.NoPrivateMessage)):
        return
    if isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument)):
        usage = {"mute": "?mute [유저] [시간]  예) ?mute @유저 1h", "ban": "?ban [유저] [사유]"}
        return await ctx.send(f"사용법: `{usage.get(ctx.command.name, '')}`")
    print(f"[{ctx.command}] {error!r}")


# ============================================================
# 실행
# ============================================================
if __name__ == "__main__":
    if not TOKEN:
        print("❌ DISCORD_TOKEN 환경변수가 없습니다!")
    else:
        threading.Thread(target=run_flask, daemon=True).start()
        print(f"🌐 웹 서버 포트: {WEB_PORT}")
        bot.run(TOKEN)
