#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "1/3 编译本地日历桥接程序..."
mkdir -p bin
swiftc -O native/anyin_cal.swift -o bin/anyin-cal -framework EventKit -framework Foundation

echo "2/3 检查并创建 iCloud「安隐」日历（首次会弹出系统日历授权，请点允许）..."
./bin/anyin-cal ensure

echo "3/3 打开手表快捷指令「安」与「隐」（请在弹出的快捷指令窗口中点击「添加快捷指令」）..."
if [ -f "shortcuts/安.shortcut" ] && [ -f "shortcuts/隐.shortcut" ]; then
  open "shortcuts/安.shortcut"
  sleep 1
  open "shortcuts/隐.shortcut"
else
  python3 shortcuts/build_shortcuts.py
  open "shortcuts/安.shortcut"
  sleep 1
  open "shortcuts/隐.shortcut"
fi

echo ""
echo "初始化完成。"
echo "下一步："
echo "  1) 在 Mac 快捷指令里右键「安」「隐」→ 详情 → 勾选「在 Apple Watch 上显示」"
echo "  2) 在 Apple Watch 表盘编辑里，把「安」和「隐」放到两个角落"
echo "  3) 运行 ./start.sh 打开本地「安隐」日历页面"
