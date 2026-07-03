#!/usr/bin/env bash
# 一键安装预测委员会的全部成员模型与依赖
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p members
cd members

clone() {  # clone <url> [extra git args...]
  local url=$1; shift
  local dir
  dir=$(basename "$url" .git)
  if [ -d "$dir/.git" ]; then
    echo "↻ 更新 $dir"; git -C "$dir" pull --ff-only || true
  else
    echo "⤓ 克隆 $dir"; git clone --depth 1 "$@" "$url"
  fi
}

clone https://github.com/Hicruben/world-cup-2026-prediction-model.git      # Elo + Dixon-Coles + 50k MC（每日更新真实赛果）
clone https://github.com/lbenz730/world_cup_2026.git --filter=blob:none    # 贝叶斯双变量 Poisson（日更预测 CSV，无需装 R）
clone https://github.com/DOsinga/football_predictions.git                  # eloratings.net Elo + Monte Carlo（本地模拟）
clone https://github.com/javierruanohdez/world-cup-2026-prediction.git     # Gradient Boosting + MC（赛前静态快照）

cd ..
echo "⤓ 安装 Python 依赖 (需要 Python 3.10+)"
python3 -m pip install --quiet sports-skills penaltyblog

node --version >/dev/null 2>&1 || echo "⚠ 未检测到 Node.js（18+），hicruben 单场预测委员将缺席"
echo "✔ 完成。试试: python3 committee.py title"
