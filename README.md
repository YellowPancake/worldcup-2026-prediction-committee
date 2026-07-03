# ⚽ World Cup 2026 预测委员会 · Prediction Committee

Multi-model + prediction-market **voting ensemble** for the FIFA World Cup 2026.

多个独立统计模型 + 预测市场组成"委员会"，各自给出概率后投票聚合出共识。任何委员数据不可用时如实缺席，**绝不伪造数据**。

```
=== 夺冠概率 · 委员会加权平均（5 名委员出席）===

    队伍     共识%   cup26   lbenz  dosinga  javier  polymarket  票数
  France     19.1    23.6    11.4    11.2    12.8      33.5       5
  Argentina  16.4    14.3    15.2    16.9    16.1      19.2       5
  Spain      15.5    14.6    13.6    22.6    13.1      12.3       5
  ...
```

## 快速开始

```bash
./setup.sh                                # 克隆全部成员模型 + 安装依赖（Python 3.10+, Node 18+）

python3 committee.py title                # 夺冠概率委员会投票（~1分钟，含1万次本地模拟）
python3 committee.py match spain germany  # 任意单场比赛委员会投票
```

## 委员名单

| 委员 | 方法 | 数据/更新 | 模式 |
|------|------|-----------|------|
| [cup26](https://github.com/Hicruben/world-cup-2026-prediction-model) | Elo + Dixon-Coles + 5万次 Monte Carlo | cup26matches.com 开放数据 (CC BY 4.0)，每场比赛后实时更新 | title |
| [lbenz](https://github.com/lbenz730/world_cup_2026) | 贝叶斯双变量 Poisson (Stan) | 仓库日更预测 CSV，`git pull` 刷新，无需装 R | title + match |
| [hicruben](https://github.com/Hicruben/world-cup-2026-prediction-model) | Elo + Dixon-Coles，条件化真实赛果 | 本地运行 `node predict.mjs`，仓库每日自动更新 | match |
| [dosinga](https://github.com/DOsinga/football_predictions) | eloratings.net Elo + Monte Carlo | 本地实时模拟 | title |
| penaltyblog | Dixon-Coles 本地拟合（时间衰减加权） | 998 场真实国际比赛（2023.11–今），随 hicruben 数据更新 | match |
| [javier](https://github.com/javierruanohdez/world-cup-2026-prediction) | Gradient Boosting + MC | 赛前静态快照，**权重 0.5** | title |
| Polymarket | 预测市场实盘（$97M+ 交易量） | [sports-skills](https://github.com/machina-sports/sports-skills) CLI，实时 | title |
| Kalshi | 预测市场实盘（CFTC 监管） | series `KXMENWORLDCUP`，实时（无挂牌价时自动缺席） | title |

## 聚合规则

- **title 模式**：各委员夺冠概率等权加权平均（静态赛前模型权重 0.5），同时展示每名委员的冠军票。
- **match 模式**：各委员给出胜/平/负概率与判定，共识取等权平均。
- 委员独立失败不影响其余委员；缺席会在 stderr 如实标注原因。

## 配套 Claude Code skills（可选）

来自 [machina-sports/sports-skills](https://github.com/machina-sports/sports-skills)（零 API key）：

```bash
npx skills add machina-sports/sports-skills -s football-data -a claude-code -g -y
# 同理可装: polymarket / kalshi / betting / markets
```

装好后直接对 Claude 说"世界杯 F 组积分榜"、"摩洛哥夺冠赔率"即可。

## License

MIT（本仓库代码）。各成员模型归属其原仓库许可证；cup26matches 开放数据为 CC BY 4.0。
