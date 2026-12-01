#!/usr/bin/env python3
"""송이 오피스 웹앱 data.json 생성기 — 실제 장부/레이더/스케줄에서 집계."""
import csv, json, collections, datetime, os, re, glob

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(BASE, ".."))
WS = os.path.normpath(os.path.join(BASE, "../../.."))

KST = datetime.timezone(datetime.timedelta(hours=9))

rows = list(csv.DictReader(open(os.path.join(DATA, "pickle_purchase_ledger.csv"), encoding="utf-8-sig")))

# 송이 단독 = 대표님 직접 구매 행 제외
mine = [r for r in rows if "직접 구매" not in (r.get("notes") or "")]
settled = [r for r in mine if r["status"] in ("적중", "미적중")]
pending = [r for r in mine if r["status"] == "대기중"]
# 정산 미완료 전체(대기중·미정산 등 표기가 달라도) — 월별 대기 집계와 대기 카드에 함께 쓴다
unsettled = [r for r in mine if r["status"] not in ("적중", "미적중")]

def won(v):
    v = int(round(float(v)))
    return f"{v:+,}원" if v else "0원"

def plain(v):
    return f"{int(round(float(v))):,}원"

by_folder = collections.defaultdict(lambda: {"n": 0, "w": 0, "l": 0, "stake": 0.0, "ret": 0.0})
SPORT = {
    "EA08-B9A0-D621-DAE0": "축구", "8A08-BEA2-7739-D1D0": "축구", "8A08-E661-7739-D430": "농구",
    "BA18-E321-D719-D300": "축구", "8208-E3A2-3671-DF50": "축구", "9209-8258-F601-D600": "농구",
    "9A11-BD65-D761-D4B0": "축구", "EA09-BD46-3709-DC50": "축구", "EA11-DF3C-7719-D990": "농구",
    "E209-DE5C-D641-D210": "농구", "CA02-0B99-5659-DA20": "농구", "E202-0C7A-7649-D7A0": "혼합",
    "F212-81D4-7769-D440": "농구", "EA1A-8DD3-9701-D330": "농구",
    "CA12-EEB1-D769-DE60": "농구", "CA1A-EEB1-D769-D0C0": "축구",
    "C203-36CE-1751-D8D0": "농구",  # 11/30 142회차 6846 새크라멘토-미네소타 (NBA)
    "E21B-8664-7641-D5C0": "농구",  # 12/01 142회차 2폴 6914 휴스턴-레이커스 + 6922 밀워키-샌안토니오 (NBA)
}
by_sport = collections.defaultdict(lambda: {"n": 0, "w": 0, "l": 0, "stake": 0.0, "ret": 0.0})

def sport_of(r):
    """종목 분류 — 표에 없는 신규 티켓은 픽 요약 키워드로 판정한다."""
    if r["ticket_no"] in SPORT:
        return SPORT[r["ticket_no"]]
    s = r.get("picks_summary") or ""
    if any(k in s for k in ("농구", "NBA", "WKBL", "KBL", "FIBA")):
        return "농구"
    if any(k in s for k in ("배구", "V리그", "KOVO")):
        return "배구"
    return "축구"

for r in settled:
    stake = float(r["bet_amount"]); ret = float(r["actual_payout"] or 0)
    folder = "단폴" if int(r["folders"]) == 1 else "다폴"
    b = by_folder[folder]
    b["n"] += 1; b["stake"] += stake; b["ret"] += ret
    b["w" if r["status"] == "적중" else "l"] += 1
    if folder == "단폴":
        s = by_sport[sport_of(r)]
        s["n"] += 1; s["stake"] += stake; s["ret"] += ret
        s["w" if r["status"] == "적중" else "l"] += 1

# ── 월별 집계 (송이 단독 · 시즌 귀속 기준) ──
# 호상 님 지시(2026-11-30): "2026-11-30 구매분부터 실전이며 2026년 12월 이력에 포함시켜라."
# → 11/30 이후 구매분은 '2026년 12월(실전)', 11/23~29 구매분만 '2026년 11월(실험·연습)'으로 귀속한다.
SEASON_START = "2026-11-30"
SEASON_LABEL = {"2026-11": "2026년 11월 (실험·연습)", "2026-12": "2026년 12월 (실전)"}
SEASON_SHORT = {"2026-11": "11월 실험", "2026-12": "12월 실전"}

def season_month(pdate):
    """구매일 → 시즌 월 키. 11/30 이후는 12월 실전으로 묶는다."""
    return "2026-12" if (pdate or "") >= SEASON_START else "2026-11"

by_month = {}
def mslot(key):
    return by_month.setdefault(key, {"n": 0, "w": 0, "l": 0, "stake": 0.0, "ret": 0.0,
                                   "pending": 0, "pending_stake": 0.0})
for r in settled:
    b = mslot(season_month(r["purchase_date"]))
    b["n"] += 1; b["stake"] += float(r["bet_amount"]); b["ret"] += float(r["actual_payout"] or 0)
    b["w" if r["status"] == "적중" else "l"] += 1
for r in unsettled:
    b = mslot(season_month(r["purchase_date"]))
    b["pending"] += 1; b["pending_stake"] += float(r["bet_amount"])
mslot("2026-12")  # 실전 첫날부터 12월 칸이 비어 있어도 화면에 보이게 한다

monthly = []
for key in sorted(by_month):
    b = by_month[key]; y_, m_ = key.split("-")
    pl = b["ret"] - b["stake"]
    monthly.append({
        "month": key, "label": SEASON_LABEL.get(key, f"{y_}년 {int(m_)}월"),
        "short": SEASON_SHORT.get(key, f"{int(m_)}월"),
        "n": b["n"], "w": b["w"], "l": b["l"], "pending": b["pending"],
        "win_rate": (b["w"] / b["n"] * 100) if b["n"] else 0.0,
        "stake": b["stake"], "ret": b["ret"], "profit": pl,
        "roi": (pl / b["stake"] * 100) if b["stake"] else 0.0,
        "pending_stake": b["pending_stake"],
    })

tot_stake = sum(float(r["bet_amount"]) for r in settled)
tot_ret = sum(float(r["actual_payout"] or 0) for r in settled)
profit = tot_ret - tot_stake
wins = sum(1 for r in settled if r["status"] == "적중")

def block(b):
    stake, ret = b["stake"], b["ret"]
    pl = ret - stake
    return {"n": b["n"], "w": b["w"], "l": b["l"], "stake": stake, "ret": ret,
            "profit": pl, "roi": (pl / stake * 100) if stake else 0}

# 화면용 정산 이력 (최근 순)
LABEL = {
    "EA08-B9A0-D621-DAE0": ("138회차", "4폴더 · 축구 2경기 적중", "-"),
    "8A08-BEA2-7739-D1D0": ("138회차", "4폴더 · 축구 2경기 적중", "-"),
    "8A08-E661-7739-D430": ("139회차", "5319 WKBL 언더 139.5", "@1.74"),
    "BA18-E321-D719-D300": ("139회차", "5351 브렌트퍼드 H-1.0 패", "@1.54"),
    "8208-E3A2-3671-DF50": ("139회차", "5356 레반테 H-1.0 패", "@1.61"),
    "9209-8258-F601-D600": ("140회차", "5567 NBA 언더 214.5", "@1.75"),
    "9A11-BD65-D761-D4B0": ("140회차", "5771 브뤼허 H+1.0", "@2.20"),
    "EA09-BD46-3709-DC50": ("140회차", "5779 릴 H+1.0", "@2.25"),
    "EA11-DF3C-7719-D990": ("140회차", "5809 NBA 언더 224.5", "@1.72"),
    "E209-DE5C-D641-D210": ("140회차", "5805+5809 NBA 2폴더", "@3.01"),
    "CA02-0B99-5659-DA20": ("140회차", "5863 카타르-한국 농구 승", "@2.20"),
    "E202-0C7A-7649-D7A0": ("140회차", "4폴더 · 농구+축구 혼합", "@23.0"),
    "F212-81D4-7769-D440": ("141회차", "6211 NBA 언더 228.5", "@1.76"),
    "EA1A-8DD3-9701-D330": ("141회차", "6227 NBA 언더 218.5", "@1.76"),
    "CA12-EEB1-D769-DE60": ("141회차", "6619 WKBL BNK 핸디 -1.5", "@1.68"),
    "CA1A-EEB1-D769-D0C0": ("141회차", "6630 K리그1 인천-강원 오버 2.5", "@2.18"),
    "EA1B-0184-B639-D500": ("141회차", "2폴 · 아코루냐 U3.5 + 클리블랜드 H-1.5 패", "@3.64"),
    "B213-0584-F731-DB10": ("141회차", "2폴 · 카타르 H+19.5 패 + 오세르 U2.5", "@3.75"),
    "CA1B-03E5-5659-D030": ("141회차", "2폴 · 레바논-중국 패 + 툴루즈 O2.5", "@4.03"),
    "C203-36CE-1751-D8D0": ("142회차", "6846 NBA 새크라멘토-미네소타 언더 220.5", "@1.77"),
    "E21B-8664-7641-D5C0": ("142회차", "2폴 · 휴스턴 U223.5 + 밀워키 O226.5 (NBA)", "@3.06"),
}

def label_of(r):
    """화면용 정산 이력 라벨 — 표에 없는 신규 티켓은 픽 요약으로 대신한다."""
    if r["ticket_no"] in LABEL:
        return LABEL[r["ticket_no"]]
    desc = re.sub(r"\s*@[\d.]+", "", r.get("picks_summary") or "").replace("_", " ")
    odds = r.get("expected_odds") or 0
    try:
        odds_txt = f"@{float(odds):.2f}"
    except Exception:
        odds_txt = "-"
    return (f"{r['round_no']}회차", desc[:60], odds_txt)

history = []
for r in settled:
    rnd, desc, odds = label_of(r)
    stake = float(r["bet_amount"]); ret = float(r["actual_payout"] or 0)
    history.append({
        "month": season_month(r["purchase_date"]), "date": r["purchase_date"][5:].replace("-", "/"),
        "round": rnd, "sport": sport_of(r), "desc": desc, "odds": odds,
        "stake": stake, "win": r["status"] == "적중",
        "result": "적중" if r["status"] == "적중" else "미적중",
        "profit": ret - stake,
    })

# ── 누적 손익 추이 (정산 완료 14건 · 구매 순) ──
equity = []
cum = 0.0
for idx, r in enumerate(settled, 1):
    rnd, desc, _odds = label_of(r)
    stake = float(r["bet_amount"]); ret = float(r["actual_payout"] or 0)
    pl = ret - stake
    cum += pl
    equity.append({
        "i": idx,
        "date": r["purchase_date"][5:].replace("-", "/"),
        "round": rnd,
        "game": r["picks_summary"].split()[0],
        "desc": desc,
        "fold": int(r["folders"]),
        "win": r["status"] == "적중",
        "stake": stake,
        "profit": round(pl, 2),
        "cum": round(cum, 2),
    })

low = min(equity, key=lambda p: p["cum"])
low_index = equity.index(low)
streak = 0
for p in reversed(equity):
    if p["profit"] > 0:
        streak += 1
    else:
        break

# 최근 7일 구매분 주간 손익 (기준일 = 가장 최근 구매일)
import datetime as _dt
_LAST = max((r["purchase_date"] for r in settled if r["purchase_date"]), default="2026-11-30")
_W0 = (_dt.date.fromisoformat(_LAST) - _dt.timedelta(days=6)).isoformat()
week = [r for r in settled if _W0 <= r["purchase_date"] <= _LAST]
week_profit = sum(float(r["actual_payout"] or 0) - float(r["bet_amount"]) for r in week)
WEEK_LABEL = f"{_W0[5:7]}/{_W0[8:10]}~{_LAST[5:7]}/{_LAST[8:10]}"

# ── 예치금 자동 계산 ──
# 11/30 10만 원 충전 직후 실확인 잔액 100,030원에서 출발해, 시즌 시작(SEASON_START) 이후
# 모든 구매의 bet_amount를 빼고 정산 완료 행의 actual_payout을 더한다.
# (재충전할 때는 BASE_BALANCE_1130 값만 실제 헤더 예치금으로 갱신할 것)
BASE_BALANCE_1130 = 100030
SEASON_BET = [r for r in mine if (r["purchase_date"] or "") >= SEASON_START]
SEASON_STAKED = sum(float(r["bet_amount"]) for r in SEASON_BET)                                   # 시즌 집행(대기 포함)
SEASON_RETURNED = sum(float(r["actual_payout"] or 0) for r in settled
                      if (r["purchase_date"] or "") >= SEASON_START)                              # 시즌 적중금
BALANCE = int(round(BASE_BALANCE_1130 - SEASON_STAKED + SEASON_RETURNED))
BAL_TXT = f"{BALANCE:,}원"

# 11/30 실전 첫날 집행·정산 내역 — 화면 문구에 그대로 반영한다.
DAY1 = SEASON_START
DAY1_BETS = [r for r in SEASON_BET if r["purchase_date"] == DAY1]
DAY1_STAKED = sum(float(r["bet_amount"]) for r in DAY1_BETS)
DAY1_HITS = [r for r in DAY1_BETS if r["status"] == "적중"]
def _ticket_no(r):
    """한경기면 경기번호, 다폴이면 '2폴'처럼 폴더 수로 표기."""
    try:
        if int(float(r.get("folders") or 1)) > 1:
            return f"{int(float(r['folders']))}폴"
    except Exception:
        pass
    return (r.get("picks_summary") or "").split()[0] if (r.get("picks_summary") or "").strip() else r["ticket_no"]
DAY1_HIT_TXT = ", ".join(
    f"{_ticket_no(r)} 적중(+{float(r['actual_payout']):,.0f}원)" for r in DAY1_HITS
) or "적중 없음"
DAY1_TXT = f"{DAY1[5:7]}/{DAY1[8:10]} 실전 첫 구매 {DAY1_STAKED:,.0f}원 집행 → {DAY1_HIT_TXT}"

# 가장 최근 구매일(오늘) 집행·정산 내역 — 매일 갱신되는 지휘실·휴게실 문구
LATEST_DAY = max((r["purchase_date"] for r in mine if r["purchase_date"]), default=DAY1)
LATEST_BETS = [r for r in SEASON_BET if r["purchase_date"] == LATEST_DAY]
LATEST_STAKED = sum(float(r["bet_amount"]) for r in LATEST_BETS)
LATEST_HITS = [r for r in LATEST_BETS if r["status"] == "적중"]
LATEST_PENDING = [r for r in LATEST_BETS if r["status"] == "대기중"]
LATEST_HIT_TXT = ", ".join(
    f"{_ticket_no(r)} 적중(+{float(r['actual_payout']):,.0f}원)" for r in LATEST_HITS
) or (f"{len(LATEST_PENDING)}건 결과 대기" if LATEST_PENDING else "적중 없음")
LATEST_TXT = f"{LATEST_DAY[5:7]}/{LATEST_DAY[8:10]} {len(LATEST_BETS)}건 {LATEST_STAKED:,.0f}원 집행 → {LATEST_HIT_TXT}"
PEND_TXT = (f" · 대기 {len(pending)}건 {plain(sum(float(r['bet_amount']) for r in pending))}"
            if pending else "")

GOAL_TARGET = 1000000
# 12월 실전 목표 달성률 = 11/30 이후 구매분의 순손익 누적 (11월 실험·연습은 제외)
GOAL_CURRENT = sum(float(r["actual_payout"] or 0) - float(r["bet_amount"])
                   for r in settled if (r["purchase_date"] or "") >= SEASON_START)
NOV_SETTLED = [r for r in settled if (r["purchase_date"] or "") < SEASON_START]
NOV_PROFIT = sum(float(r["actual_payout"] or 0) - float(r["bet_amount"]) for r in NOV_SETTLED)
NOV_STAKE = sum(float(r["bet_amount"]) for r in NOV_SETTLED)
df_ = by_folder["다폴"]; sp_ = by_folder["단폴"]; bk = by_sport["농구"]
df_txt = "전부 미적중" if df_["w"] == 0 else f"{df_['w']}승 {df_['l']}패"

def wait_brief(s):
    """픽 요약에서 배당 표기만 덜어낸 짧은 설명."""
    s = re.sub(r"\s*@[\d.]+", "", s or "").replace("_", " ")
    return s if len(s) <= 96 else s[:95] + "…"

def short_leg(leg):
    """한 다리(경기)를 '번호 팀 마켓' 세 토막으로 줄인다 — 오피스 대기 카드용.
    예) '6914 휴스턴 로케츠-LA 레이커스(U/O 223.5 언더 @1.75)' → '6914 휴스턴 U223.5'
    """
    leg = re.sub(r"\s*@[\d.]+", "", leg or "").strip()
    m = re.match(r"(\d{4})\s+(.+)", leg)
    if not m:
        return leg[:26]
    no, rest = m.group(1), m.group(2)
    team_part = rest.split("(")[0].split("（")[0].strip()
    team = re.split(r"[-_]", team_part)[0].strip().split()[0] if team_part.strip() else ""
    inner = ""
    mm = re.search(r"[\(\（](.+?)[\)\）]", rest)
    if mm:
        inner = re.sub(r"\s*@[\d.]+", "", mm.group(1)).strip()
    market = ""
    if inner:
        uo = re.search(r"(\d+(?:\.\d+)?)\s*(언더|오버)", inner)
        hd = re.search(r"H\s*([+-]?\d+(?:\.\d+)?)", inner)
        if uo:
            market = ("U" if uo.group(2) == "언더" else "O") + uo.group(1)
        elif hd:
            side = "패" if "패" in inner else ("승" if "승" in inner else "")
            market = f"H{hd.group(1)}" + (f" {side}" if side else "")
        elif "승패" in inner:
            market = "승패 " + (inner.split("=")[-1].strip() if "=" in inner else "")
        else:
            market = re.sub(r"\s+", " ", inner)[:12]
    return " ".join(x for x in (no, team, market) if x).strip()

def short_picks(summary):
    """다폴이면 다리별 요약을 ' · '로 잇는다."""
    legs = [x for x in re.split(r"\s*[×xX]\s*", summary or "") if x.strip()]
    return " · ".join(short_leg(x) for x in legs) if legs else ""

waiting = []
for r in unsettled:
    summary = r["picks_summary"] or ""
    dups = re.findall(r"(?<![\d.])(\d{4})(?![\d.])", summary)
    no = "+".join(dups[:3]) if dups else summary.split()[0]
    folds = int(r["folders"] or 1)
    bought = re.search(r"구매\s*(\d{2}:\d{2})", r.get("notes") or "")
    waiting.append({
        "month": season_month(r["purchase_date"]),
        "round": f"{r['round_no']}회차", "no": no,
        "fold": folds, "fold_label": "단폴" if folds == 1 else f"{folds}폴",
        "short": short_picks(summary),
        "desc": wait_brief(summary),
        "odds": f'@{float(r["expected_odds"]):,.2f}',
        "odds_value": float(r["expected_odds"] or 0),
        "date": r["purchase_date"][5:].replace("-", "/"),
        "bought": bought.group(1) if bought else "",
        "stake": float(r["bet_amount"]), "expect": float(r["expected_payout"] or 0),
        "note": f"{folds}폴더 · {r['purchase_date'][5:].replace('-', '/')} 구매 · 결과 집계 전",
    })

radar_state = json.load(open(os.path.join(
    WS, "scheduled-actions/⚡-실시간-시차-갭-부상-레이더/state/radar.json"), encoding="utf-8"))
live_markets = sum(1 for v in radar_state["last_odds"].values() if v)
checked_at = radar_state["checked_at"]
inj_teams = sum(1 for v in radar_state["last_inj"].values() if v)

# ---------------------------------------------------------------- 레이더실 동적 알림
# 2026-12-01: 11/29 스캔분(6813·6812·6820·6829)을 코드에 박아두던 구간을 걷어내고
#   radar.json 의 최근 감지 이력 + 해외 갭 원장(overseas_gap_log.csv) 최신 기록에서 읽는다.
SNAPS = os.path.join(DATA, "snapshots")
GAP_LOG = os.path.join(DATA, "overseas_gap_log.csv")

def _csv_rows(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh))
    except (OSError, UnicodeDecodeError):
        return []

def _num(v):
    try:
        return float(str(v).replace("+", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None

def _brief_game_names():
    """최신 자동브리핑 표에서 경기번호 -> 경기명 (스냅샷에 없는 당일 늦게 공시된 경기 보완)."""
    path = os.path.join(DATA, "analysis", "실시간_전경기_자동브리핑.md")
    out = {}
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError:
        return out
    for line in lines:
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        m = re.match(r"^(\d{4,5})", cells[0]) if cells else None
        if not m:
            continue
        no = int(m.group(1))
        for c in cells[1:]:
            if " vs " in c:
                game = re.sub(r"\s*\(.*$", "", c).strip()
                if game and no not in out:
                    out[no] = {"game": game, "league": ""}
                break
    return out


def _snapshot_games():
    """경기번호 -> {game, league} : 스냅샷 CSV + 최신 브리핑 표."""
    files = sorted((p for p in glob.glob(os.path.join(SNAPS, "*round*.csv"))
                    if not os.path.basename(p).startswith("_")), key=os.path.getmtime)
    out = {}
    for p in files[-3:]:
        for row in _csv_rows(p):
            try:
                no = int(row.get("match_no") or "")
            except (TypeError, ValueError):
                continue
            home, away = row.get("home_team") or "", row.get("away_team") or ""
            if no not in out and home and away:
                out[no] = {"game": f"{home} vs {away}", "league": row.get("league") or ""}
    for no, g in _brief_game_names().items():
        out.setdefault(no, g)
    return out

def build_radar_alerts(state, games, limit=6):
    """① radar.json 최근 24시간 감지 ② overseas_gap_log.csv 최신 포착 — 최신순."""
    now = datetime.datetime.now(KST)
    fresh = []
    for key, ts in (state.get("seen_alerts") or {}).items():
        try:
            t = datetime.datetime.fromisoformat(str(ts))
        except ValueError:
            continue
        if (now - t).total_seconds() <= 86400:
            fresh.append((t, key))
    fresh.sort(reverse=True)
    TAG = {"crash": "급락", "drop": "변동", "gap": "갭", "ev": "EV", "inj": "부상", "suo": "U/O"}
    PRIORITY = {"crash": 0, "suo": 1, "gap": 2, "ev": 3, "inj": 4, "drop": 5}
    radar_now = []
    for t, key in sorted(fresh, key=lambda x: (PRIORITY.get(str(x[1]).split(":")[0], 9), -x[0].timestamp())):
        parts = str(key).split(":")
        kind = parts[0]
        if kind not in TAG:
            continue
        no = parts[2] if len(parts) > 2 else ""
        g = games.get(int(no)) if no.isdigit() else None
        market = ""
        gap_txt = ""
        if kind == "crash":
            market = "오픈 대비 급락" + (f" · {parts[4]}로" if len(parts) > 4 else "")
        elif kind == "drop":
            market = "배당 급변" + (f" · {parts[4]}로" if len(parts) > 4 else "")
        elif kind == "gap":
            market = f"라인갭 {parts[3]}→{parts[4]}" if len(parts) > 4 else "라인갭"
            if len(parts) > 4:
                a, b = _num(parts[3]), _num(parts[4])
                gap_txt = f"{b - a:+.1f}" if a is not None and b is not None else ""
        elif kind == "suo":
            market = "언오버 " + (parts[3] if len(parts) > 3 else "")
        elif kind == "inj":
            market = f"{parts[2]} {parts[3]} 결장" if len(parts) > 3 else "결장자"
        elif kind == "ev":
            market = "실질 EV" + (f" {parts[3]}" if len(parts) > 3 else "")
        radar_now.append({"tag": TAG[kind], "no": no,
                          "game": (g or {}).get("game") or "-",
                          "market": market, "line": "", "gap": gap_txt, "ev": "—" if not market else "",
                          "why": f"{t.astimezone(KST).strftime('%m/%d %H:%M')} 레이더 감지",
                          "hot": kind in ("crash", "suo")})

    log_alerts = []
    rows = [r for r in _csv_rows(GAP_LOG)
            if (r.get("match_no") or "").isdigit() and (r.get("round_no") or "").isdigit()
            and _num(r.get("ev_est")) is not None]
    for r in reversed(rows):
        gap, ev = _num(r.get("gap_diff")), _num(r.get("ev_est"))
        note = (r.get("injury_note") or "").strip()
        res = (r.get("actual_result") or "").strip()
        log_alerts.append({
            "tag": "갭" if (gap is not None and abs(gap) >= 1) else "EV",
            "no": r["match_no"], "game": (r.get("match_name") or "").strip(),
            "market": (r.get("market") or "").strip(),
            "line": f"{r.get('betman_line_or_odds')} vs {r.get('overseas_fair_or_line')}",
            "gap": f"{gap:+.1f}" if gap is not None else "—",
            "ev": f"{ev:.3f}" if ev is not None else "—",
            "why": f"{r.get('date','')[5:]} {res or note[:46]}".strip(),
            "hot": (ev is not None and ev >= 0.95) or (gap is not None and abs(gap) >= 2),
        })
        if len(log_alerts) >= limit:
            break

    alerts, seen_no = [], set()
    for a in radar_now[:3] + log_alerts:
        k = (a["tag"], a["no"])
        if k in seen_no:
            continue
        seen_no.add(k)
        alerts.append(a)
    return alerts[:limit]

_RADAR_GAMES = _snapshot_games()
RADAR_ALERTS = build_radar_alerts(radar_state, _RADAR_GAMES)
_m = re.search(r"\d{2}/\d{2}", RADAR_ALERTS[0]["why"]) if RADAR_ALERTS else None
_RADAR_WHY = _m.group(0) if _m else ""


def _latest_snapshot_round_markets():
    """오늘 스캔 마켓 수 = 오늘 가장 늦은 스냅샷 CSV의 행 수·회차."""
    files = sorted((p for p in glob.glob(os.path.join(SNAPS, "*round*.csv"))
                    if not os.path.basename(p).startswith("_")), key=os.path.getmtime)
    best, best_ts = (0, ""), ""
    for p in files[-4:]:
        rows = _csv_rows(p)
        if not rows:
            continue
        ts = rows[0].get("snapshot_time") or ""
        if ts >= best_ts:
            rnd = next((r.get("round_no") for r in rows if r.get("round_no")), "")
            cand = (len(rows), rnd)
            if ts > best_ts or cand[0] > best[0]:   # 같은 시각이면 더 많이 담은 스냅샷을 쓴다
                best = cand
            best_ts = ts
    return best


def _brief_markets():
    """최신 자동브리핑 제목의 발매중 마켓 수·시각."""
    path = os.path.join(DATA, "analysis", "실시간_전경기_자동브리핑.md")
    try:
        head = open(path, encoding="utf-8").readline()
    except OSError:
        return 0, ""
    m = re.search(r"(\d{2}:\d{2}) KST · (\d+)회차 발매중 (\d+)마켓", head)
    if not m:
        return 0, ""
    return int(m.group(3)), f"{m.group(1)} · {m.group(2)}회차"


def _db_rows():
    try:
        with open(os.path.join(DATA, "betman_proto_full_2024_2026.csv"), encoding="utf-8-sig") as fh:
            return max(0, sum(1 for _ in fh) - 1)
    except OSError:
        return 130731


db_total = _db_rows()
_SCAN_N, _SCAN_RND = _latest_snapshot_round_markets()
_BRIEF_N, _BRIEF_AT = _brief_markets()
now = datetime.datetime.now(KST).replace(microsecond=0)
def _cycle_text(fm):
    """action.md 프런트매터의 schedule 을 사람이 읽는 주기 문구로."""
    m_int = re.search(r"every:\s*'?(\d+[mh])", fm)
    times = re.findall(r"at:\s*'?\"?(\d{2}:\d{2})", fm)
    if "interval" in fm and m_int:
        v = m_int.group(1)
        return v.replace("m", "분").replace("h", "시간") + "마다"
    if times:
        return "매일 " + " · ".join(times)
    return "정기"


def load_schedule():
    """실제 등록된 정기 액션 메타에서 스케줄 카드를 만든다(하드코딩 금지)."""
    items = []
    root = os.path.join(WS, "scheduled-actions")
    skip = ("에스디아이", "Muse", "muse", "explore", "my-day", "heartbeat", "아침 브리핑")
    try:
        names = sorted(os.listdir(root))
    except Exception:
        return items
    for n in names:
        p = os.path.join(root, n)
        mp = os.path.join(p, "meta.json")
        ap = os.path.join(p, "action.md")
        if not (os.path.isdir(p) and os.path.exists(mp) and os.path.exists(ap)):
            continue
        try:
            txt = open(ap, encoding="utf-8").read()
            meta = json.load(open(mp, encoding="utf-8"))
        except Exception:
            continue
        if "paused: true" in txt or not meta.get("next_run_at"):
            continue          # 다음 실행이 잡혀 있지 않으면 가동 중이 아니다
        if meta.get("state") in ("paused", "completed", "draft"):
            continue
        title = n
        fm = ""
        if txt.startswith("---"):
            parts = txt.split("---", 2)
            if len(parts) >= 3:
                fm = parts[1]
        for line in (fm or txt).splitlines():
            if line.startswith("title:"):
                title = line.split(":", 1)[1].strip().strip('"').strip("'")
                break
        if any(k in title for k in skip):
            continue
        items.append({"icon": "⚡", "name": title, "cycle": _cycle_text(fm),
                      "next": meta.get("next_run_at") or "", "mode": "daily", "note": ""})
    items.sort(key=lambda x: x["next"])
    return items[:6]

data = {
    "meta": {
        "generated_at": now.isoformat(),
        "generated_label": now.strftime("%m월 %d일 %H:%M"),
        "office": "송이 프로토 본부",
        "round": "142회차",
        "level": "Lv.3 송이",
        "parts": 4,
        "balance": BALANCE,
    },
    "command": {
        "title": "지휘실",
        "subtitle": "오늘의 운용 총괄",
        "kpis": [
            {"label": "정산 완료", "value": f"{len(settled)}건", "sub": f"{wins}승 {len(settled)-wins}패"},
            {"label": "순손익", "value": won(profit), "sub": f"ROI {profit/tot_stake*100:+.2f}%"},
            {"label": "대기중", "value": f"{len(pending)}건", "sub": plain(sum(float(r['bet_amount']) for r in pending))},
        ],
        "folder": [dict(name=k, **block(v)) for k, v in by_folder.items()],
        "sport": [dict(name=k, **block(v)) for k, v in by_sport.items()],
        "stake": tot_stake, "ret": tot_ret, "profit": profit,
        "next": f"{LATEST_TXT}{PEND_TXT} · 잔여 {BAL_TXT} → 12월 순수익 100만 원 목표",
    },
    "radar": {
        "title": "레이더실",
        "subtitle": "15분 무인 시차 갭·부상 감시",
        "kpis": [
            {"label": "감시 마켓", "value": f"{live_markets}개", "sub": f"발매 {len(radar_state['last_odds'])}마켓"},
            {"label": "포착 신호", "value": f"{len(RADAR_ALERTS)}건", "sub": f"최근 {_RADAR_WHY} 스캔분" if _RADAR_WHY else "radar.json·해외갭 원장"},
            {"label": "최근 체크", "value": checked_at[11:16], "sub": "KST"},
        ],
        "checked_at": checked_at,
        "inj_teams": inj_teams,
        "alerts": RADAR_ALERTS,
        "note": f"잔여 예치금 {BAL_TXT} · {LATEST_TXT} — 실질 EV 0.95 또는 2.0점 갭 자리만",

    },
    "analysis": {
        "title": "데이터 분석실",
        "subtitle": "2024~2026 국내배당 13만 건",
        "kpis": [
            {"label": "누적 경기", "value": f"{db_total:,}", "sub": "2024~2026"},
            {"label": "오늘 스캔", "value": f"{_SCAN_N}마켓", "sub": f"{_SCAN_RND}회차 배당 공시분" if _SCAN_RND else "최신 스냅샷"},
            {"label": "브리핑 마켓", "value": f"{_BRIEF_N}", "sub": f"{_BRIEF_AT} 자동브리핑" if _BRIEF_AT else "자동브리핑"},
        ],
        "sports": [
            {"name": "축구", "n": 62275}, {"name": "야구", "n": 45489},
            {"name": "농구", "n": 17935}, {"name": "배구", "n": 5032},
        ],
        "work": [
            "141회차 6다리 공식 결과 전수 정산 · 3티켓 미적중 확정",
            "DB 조건부 셀렉션 스캔(리그·마켓·배당구간)",
            "142회차 아침 3중 검문 — 통과 0건(최고 EV 0.936)",
            "10:11 레이더 포착 6846 시차 갭 +2.0점(EV 0.950) → 언더 1만 원 집행",
            "VSiN 부상 리포트 — MIN 에드워즈·라멜로 볼·디빈첸조 OUT / SAC 라빈·레이노 OUT",

            "해외(DK) 대조 — NBA 2경기 + 유럽축구 3경기 라인갭 환산",
        ],
    },
    "settlement": {
        "title": "정산실",
        "subtitle": "송이 단독 장부 · 월별 실적",
        "kpis": [
            {"label": "정산", "value": f"{len(settled)}건", "sub": f"{wins}승 {len(settled)-wins}패"},
            {"label": "적중률", "value": f"{wins/len(settled)*100:.1f}%", "sub": f"투입 {tot_stake:,.0f}원"},
            {"label": "잔여 예치금", "value": BAL_TXT, "sub": f"{LATEST_DAY[5:7]}/{LATEST_DAY[8:10]} {LATEST_HIT_TXT[:28]} 반영"},
        ],
        "history": list(reversed(history)),
        "waiting": waiting,
        "monthly": monthly,
        "totals": {"n": len(settled), "w": wins, "l": len(settled) - wins,
                   "pending": len(unsettled),
                   "win_rate": wins / len(settled) * 100 if settled else 0.0,
                   "stake": tot_stake, "ret": tot_ret, "profit": profit,
                   "roi": profit / tot_stake * 100},
    },
    "lounge": {
        "title": "휴게실",
        "subtitle": "12월 목표 달성률 · 누적 손익 추이",
        "kpis": [
            {"label": "12월 달성률", "value": f"{GOAL_CURRENT/GOAL_TARGET*100:.1f}%", "sub": "목표 100만 원"},
            {"label": "11월 프리시즌", "value": won(NOV_PROFIT), "sub": f"{len(NOV_SETTLED)}건 · {(NOV_PROFIT/NOV_STAKE*100 if NOV_STAKE else 0):+.2f}%"},
            {"label": "최근 7일", "value": won(week_profit), "sub": f"{WEEK_LABEL} 주간"},
        ],
        "goal": {
            "title": "12월 순수익 100만 원",
            "target": GOAL_TARGET,
            "current": GOAL_CURRENT,
            "pct": GOAL_CURRENT / GOAL_TARGET * 100,
            "start": "2026-12-01",
            "dday": f"12월 실전 누적 {len(SEASON_BET)}건 집행 · {LATEST_TXT} · 잔여 {BAL_TXT}",
            "caption": "원금 제외 순수익 기준 · 초기 자본 10만 원(최대 20만 원) · 12/1 0시 출발, 매일 13:00 리포트로 갱신",
            "preseason": {
                "label": "11월 프리시즌 누적",
                "profit": NOV_PROFIT, "n": len(NOV_SETTLED),
                "wins": sum(1 for r in NOV_SETTLED if r["status"] == "적중"),
                "roi": (NOV_PROFIT / NOV_STAKE * 100) if NOV_STAKE else 0.0,
                "week_label": WEEK_LABEL, "week_profit": week_profit,
            },
        },
        "equity_curve": equity,
        "trend": {
            "low": low["cum"], "low_date": low["date"], "low_round": low["round"],
            "low_index": low_index, "last": equity[-1]["cum"],
            "recover": round(equity[-1]["cum"] - low["cum"], 2), "streak": streak,
        },
        "message": {
            "title": "송이의 한마디",
            "body": [
                f"다폴 {df_['n']}건은 {df_txt}({won(df_['ret']-df_['stake'])}), "
                f"단폴 {sp_['n']}건은 {sp_['w']}승 {sp_['l']}패({won(sp_['ret']-sp_['stake'])})예요. "
                f"그중 농구 단폴이 {bk['w']}승 {bk['l']}패 {(bk['ret']-bk['stake'])/bk['stake']*100:+.2f}% — 12월에 반복할 한 줄이 여기 있어요.",
                f"11/30 10만 원 충전으로 실전을 시작했어요(예치금 {BASE_BALANCE_1130:,}원 → 지금 {BAL_TXT}). "
                "아침 스캔은 통과 0건이었지만, 10:11 레이더가 6846 새크라멘토-미네소타 총점이 DK·BetMGM 220.5→218.5로 2.0점 급락한 걸 잡아 언더 @1.77에 10,000원 들어갔고, "
                "결과는 적중 — 적중금 17,700원이 예치금에 들어왔어요.",
                "11월 19건(9승 10패, -9,870원)은 \"실험·연습\"으로 장부에 남기고, 11/30부터 들어오는 모든 구매는 12월 실전 실적으로 쌓습니다.",
            ],
            "sign": "— 송이",
        },
        "rules": [
            "배당 조회는 비로그인, 구매 때만 로그인 후 즉시 로그아웃",
            "실전 기준: 실질 EV 0.95 이상 또는 2.0점 이상 갭 + 정보 우위",
            "단폴 중심 · 다폴은 검증된 조합만 소액",
            "모든 판단은 2024~2026 누적 배당 DB의 조건부 적중률·ROI로 검증",
            "12월 목표: 초기 자본 최대 20만원, 원금 제외 순수익 100만원",
        ],
    },
    "schedule": load_schedule(),
}

out = os.path.join(BASE, "data.json")
json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps({"settled": len(settled), "wins": wins, "stake": tot_stake, "ret": tot_ret,
                  "equity": [(p["date"], p["profit"], p["cum"]) for p in equity],
                  "trend": {"low": low["cum"], "last": cum, "week": week_profit}, 
                  "profit": profit, "roi": round(profit/tot_stake*100, 2),
                  "folder": {k: block(v) for k, v in by_folder.items()},
                  "sport": {k: block(v) for k, v in by_sport.items()},
                  "live_markets": live_markets, "inj_teams": inj_teams,
                  "balance": {"base": BASE_BALANCE_1130, "staked": SEASON_STAKED,
                              "returned": SEASON_RETURNED, "balance": BALANCE}},
                 ensure_ascii=False, indent=1))
print("wrote", out, os.path.getsize(out), "bytes")

# index.html의 오프라인 폴백 블록도 같은 데이터로 갱신
html_path = os.path.join(BASE, "index.html")
html = open(html_path, encoding="utf-8").read()
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
new_html, n = re.subn(r"/\*FALLBACK_START\*/.*?/\*FALLBACK_END\*/",
                      "/*FALLBACK_START*/" + payload + "/*FALLBACK_END*/", html, flags=re.S)
if n == 1:
    open(html_path, "w", encoding="utf-8").write(new_html)
    print("index.html fallback refreshed")
else:
    print("WARN: fallback block not found (replacements=%d)" % n)
