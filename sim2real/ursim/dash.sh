#!/bin/bash
# 容器內呼叫 Dashboard Server（29999 不對外開放）；用法：dash.sh "power on" "brake release"
exec 3<>/dev/tcp/127.0.0.1/29999 || exit 1
read -t 5 -r line <&3; echo "< $line"
for c in "$@"; do echo "$c" >&3; read -t 10 -r line <&3; echo "> $c | $line"; sleep 1; done
exec 3>&-
