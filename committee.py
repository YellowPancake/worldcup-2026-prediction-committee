#!/usr/bin/env python3
"""World Cup 2026 预测委员会 — 多模型投票聚合器.

成员（每个成员独立产出概率，失败则缺席，绝不伪造数据）:

  title 模式（夺冠概率投票）:
    - cup26      Elo + Dixon-Coles + 50k Monte Carlo（cup26matches.com 实时开放数据, 每场比赛后更新）
    - lbenz      贝叶斯双变量 Poisson + 10k 模拟（lbenz730/world_cup_2026, 每日更新, git pull 刷新）
    - dosinga    eloratings.net Elo + Monte Carlo（DOsinga/football_predictions, 本地实时模拟）
    - javier     Gradient Boosting + Monte Carlo（javierruanohdez, 赛前静态快照, 权重减半）
    - polymarket 预测市场实盘价格（实时）
    - kalshi     预测市场实盘价格（实时, CFTC 监管）

  match 模式（单场比赛投票）:
    - hicruben   Elo + Dixon-Coles（node predict.mjs, 基于真实赛果条件化）
    - lbenz      贝叶斯 Poisson 单场预测（game_predictions.csv, 需该场次在表中）
    - penaltyblog Dixon-Coles 拟合 998 场真实国际比赛（本地拟合, 时间衰减加权）

用法:
    python3 committee.py title                # 夺冠概率委员会投票
    python3 committee.py match spain germany  # 单场委员会投票
"""
import csv
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
# 成员模型仓库统一放在 members/（运行 ./setup.sh 自动克隆），可用 WC_MEMBERS_DIR 覆盖
MEMBERS = Path(os.environ.get("WC_MEMBERS_DIR", BASE / "members"))
HICRUBEN = MEMBERS / "world-cup-2026-prediction-model"
LBENZ = MEMBERS / "world_cup_2026"
DOSINGA = MEMBERS / "football_predictions"
JAVIER = MEMBERS / "world-cup-2026-prediction"

ALIASES = {
    "south korea": "korea republic", "usa": "united states",
    "ivory coast": "cote d'ivoire", "czechia": "czech republic",
}


def norm(name):
    n = name.strip().lower().replace("-", " ").replace("&", "and")
    return ALIASES.get(n, n)


# ---------------- title mode members ----------------

def member_cup26():
    with urllib.request.urlopen("https://cup26matches.com/data/probabilities.json", timeout=15) as r:
        data = json.load(r)
    out = {}
    for t in data["teams"]:
        out[norm(t["slug"])] = float(t["pChampion"]) * 100
    if not out:
        raise RuntimeError("empty cup26 probabilities")
    return out


def member_lbenz_title():
    out = {}
    with open(LBENZ / "predictions" / "sim_results.csv") as f:
        for row in csv.DictReader(f):
            out[norm(row["team"])] = float(row["champ"]) * 100
    return out


def member_dosinga_title(n_sims=10000):
    res = subprocess.run(
        [sys.executable, "simulate.py", "tournaments/wc_2026.yaml", "--n", str(n_sims)],
        cwd=DOSINGA, capture_output=True, text=True, timeout=600)
    out = {}
    for line in res.stdout.splitlines():
        m = re.match(r"\s{2}(\S.*?)\s{2,}[\d.]+%.*?([\d.]+)%\s*$", line)
        if m:
            out[norm(m.group(1))] = float(m.group(2))
    if not out:
        raise RuntimeError("simulate.py output parse failed")
    return out


def member_javier_title():
    out = {}
    with open(JAVIER / "simulation_results" / "world_cup_2026_winner_probabilities.csv") as f:
        for row in csv.DictReader(f):
            out[norm(row["team"])] = float(row["probability_percent"])
    return out


def _sports_skills(module, command, **kw):
    cmd = ["sports-skills", module, command] + [f"--{k}={v}" for k, v in kw.items()]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return json.loads(res.stdout)


def member_polymarket_title():
    # event 30615 = "2026 FIFA World Cup Winner"（60 个子市场, $97M+ 交易量）
    d = _sports_skills("polymarket", "get_event_details", event_id=30615)
    out = {}
    markets = d["data"].get("markets") or d["data"].get("event", {}).get("markets", [])
    for mkt in markets:
        m = re.match(r"Will (.+?) win the 2026 FIFA World Cup\?", mkt.get("question", ""))
        if m and mkt.get("status") == "active":
            yes = next((o["price"] for o in mkt.get("outcomes", []) if o["name"] == "Yes"), None)
            if yes is not None:
                out[norm(m.group(1))] = float(yes) * 100
    if not out:
        raise RuntimeError("no polymarket title markets found")
    return out


def member_kalshi_title():
    d = _sports_skills("kalshi", "get_markets", series_ticker="KXMENWORLDCUP")
    out = {}
    for mkt in d["data"].get("markets", []):
        m = re.search(r"Will (.+?) win the .*World Cup", mkt.get("title", ""))
        bid, ask, last = (mkt.get("yes_bid") or 0), (mkt.get("yes_ask") or 0), (mkt.get("last_price") or 0)
        price = (bid + ask) / 2 if bid and ask else last  # kalshi 价格单位为美分 = 概率%
        if m and price > 0:
            out[norm(m.group(1))] = float(price)
    if not out:
        raise RuntimeError("kalshi World Cup markets exist but have no live prices")
    return out


# ---------------- match mode members ----------------

def member_hicruben_match(a, b):
    res = subprocess.run(["node", "predict.mjs", a, b], cwd=HICRUBEN,
                         capture_output=True, text=True, timeout=60)
    txt = res.stdout
    pw = re.search(rf"{a}\s+win\s+([\d.]+)%", txt, re.I)
    pd = re.search(r"draw\s+([\d.]+)%", txt, re.I)
    pl = re.search(rf"{b}\s+win\s+([\d.]+)%", txt, re.I)
    if not (pw and pd and pl):
        raise RuntimeError(f"predict.mjs parse failed: {txt[:200]}")
    return {"win": float(pw.group(1)), "draw": float(pd.group(1)), "loss": float(pl.group(1))}


def member_lbenz_match(a, b):
    na, nb = norm(a), norm(b)
    with open(LBENZ / "predictions" / "game_predictions.csv") as f:
        rows = [r for r in csv.DictReader(f)
                if {norm(r["team1"] or ""), norm(r["team2"] or "")} == {na, nb}
                and r["win"] != "NA"]
    if not rows:
        raise RuntimeError("fixture not in lbenz game_predictions.csv")
    r = rows[-1]  # latest occurrence
    w, d, l = float(r["win"]), float(r["draw"]), float(r["loss"])
    if norm(r["team1"]) != na:
        w, l = l, w
    return {"win": w * 100, "draw": d * 100, "loss": l * 100}


def member_penaltyblog_match(a, b):
    import numpy as np
    import pandas as pd
    import penaltyblog as pb

    recs = []
    d1 = json.load(open(HICRUBEN / "data" / "results.json"))
    for m in d1["matches"]:
        recs.append((m["date"], norm(m["homeName"]), norm(m["awayName"]), m["hg"], m["ag"]))
    d2 = json.load(open(HICRUBEN / "data" / "wc2026-results.json"))
    for m in d2["matches"]:
        if m.get("status") == "FT" and m.get("g1") is not None:
            recs.append((m["date"], norm(m["team1"]), norm(m["team2"]), m["g1"], m["g2"]))
    df = pd.DataFrame(recs, columns=["date", "home", "away", "hg", "ag"])
    df["date"] = pd.to_datetime(df["date"])
    na, nb = norm(a), norm(b)
    if na not in set(df.home) | set(df.away) or nb not in set(df.home) | set(df.away):
        raise RuntimeError(f"team not in dataset: {na} / {nb}")
    weights = pb.models.dixon_coles_weights(df["date"], 0.001)
    model = pb.models.DixonColesGoalModel(
        df["hg"].values, df["ag"].values, df["home"].values, df["away"].values, weights)
    model.fit()
    probs = model.predict(na, nb)
    hw, dr, aw = float(probs.home_win), float(probs.draw), float(probs.away_win)
    # 中立场地：反向再预测一次取平均，抵消主场参数
    probs2 = model.predict(nb, na)
    hw = (hw + float(probs2.away_win)) / 2
    dr = (dr + float(probs2.draw)) / 2
    aw = (aw + float(probs2.home_win)) / 2
    s = hw + dr + aw
    return {"win": hw / s * 100, "draw": dr / s * 100, "loss": aw / s * 100}


# ---------------- aggregation ----------------

def vote_title(top=12):
    members = {
        "cup26 (Elo+DC+MC 实时)": (member_cup26, 1.0),
        "lbenz (贝叶斯Poisson 日更)": (member_lbenz_title, 1.0),
        "dosinga (Elo MC 本地)": (member_dosinga_title, 1.0),
        "javier (GBM 赛前静态)": (member_javier_title, 0.5),
        "polymarket (市场)": (member_polymarket_title, 1.0),
        "kalshi (市场)": (member_kalshi_title, 1.0),
    }
    results, weights = {}, {}
    for name, (fn, w) in members.items():
        try:
            r = fn()
            if r:
                results[name], weights[name] = r, w
                print(f"  ✓ {name}: {len(r)} 队", file=sys.stderr)
        except Exception as e:
            print(f"  ✗ {name} 缺席: {e}", file=sys.stderr)
    if not results:
        sys.exit("所有委员均缺席，无法投票")

    teams = set().union(*results.values())
    agg = {}
    for t in teams:
        num = den = 0.0
        for name, r in results.items():
            if t in r:
                num += weights[name] * r[t]
                den += weights[name]
        agg[t] = (num / den, sum(1 for r in results.values() if t in r))

    print(f"\n=== 夺冠概率 · 委员会加权平均（{len(results)} 名委员出席）===\n")
    hdr = ["队伍", "共识%"] + [n.split(" ")[0] for n in results] + ["票数"]
    print("  " + "  ".join(f"{h:>12}" for h in hdr))
    champs = [max(r, key=r.get) for r in results.values()]
    for t, (p, cnt) in sorted(agg.items(), key=lambda kv: -kv[1][0])[:top]:
        row = [t.title()[:12], f"{p:.1f}"]
        row += [f"{results[n].get(t, float('nan')):.1f}" if t in results[n] else "—" for n in results]
        row += [str(cnt)]
        print("  " + "  ".join(f"{c:>12}" for c in row))
    from collections import Counter
    votes = Counter(champs)
    print("\n  各委员冠军票:", ", ".join(f"{t.title()}×{c}" for t, c in votes.most_common()))


def vote_match(a, b):
    members = {
        "hicruben (Elo+DC 条件化)": lambda: member_hicruben_match(a, b),
        "lbenz (贝叶斯Poisson)": lambda: member_lbenz_match(a, b),
        "penaltyblog (DC 本地拟合)": lambda: member_penaltyblog_match(a, b),
    }
    results = {}
    for name, fn in members.items():
        try:
            results[name] = fn()
            print(f"  ✓ {name}", file=sys.stderr)
        except Exception as e:
            print(f"  ✗ {name} 缺席: {e}", file=sys.stderr)
    if not results:
        sys.exit("所有委员均缺席，无法投票")

    print(f"\n=== {a.title()} vs {b.title()} · 委员会投票（{len(results)} 名委员出席）===\n")
    print(f"  {'委员':<28}{a.title()+' 胜':>12}{'平':>9}{b.title()+' 胜':>12}{'→ 判定':>10}")
    for name, r in results.items():
        pick = a if r["win"] > max(r["draw"], r["loss"]) else (b if r["loss"] > r["draw"] else "draw")
        print(f"  {name:<30}{r['win']:>9.1f}%{r['draw']:>8.1f}%{r['loss']:>9.1f}%   {pick.title():>8}")
    avg = {k: sum(r[k] for r in results.values()) / len(results) for k in ("win", "draw", "loss")}
    pick = a if avg["win"] > max(avg["draw"], avg["loss"]) else (b if avg["loss"] > avg["draw"] else "draw")
    print(f"  {'—— 共识（等权平均）':<27}{avg['win']:>9.1f}%{avg['draw']:>8.1f}%{avg['loss']:>9.1f}%   {pick.title():>8}")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "title":
        vote_title()
    elif len(sys.argv) == 4 and sys.argv[1] == "match":
        vote_match(sys.argv[2], sys.argv[3])
    else:
        print(__doc__)
