#!/usr/bin/env bash
# W7 Linux/WSL 日志分析实战脚本：统计访问日志错误率与来源 IP/状态码 TOP 10
# 预期日志格式（空格分隔 6 列）：
# <timestamp> <client_ip> <method> <path> <status_code> <latency>
# 示例：2026-11-26T10:01:02Z 10.0.0.2 POST /chat 500 5012ms

set -euo pipefail

TMP_FILE=""
cleanup() {
    if [[ -n "$TMP_FILE" && -f "$TMP_FILE" ]]; then
        rm -f "$TMP_FILE"
    fi
}
trap cleanup EXIT

if [[ $# -ge 1 ]]; then
    LOG_FILE="$1"
    if [[ ! -f "$LOG_FILE" ]]; then
        echo "错误：找不到日志文件 '$LOG_FILE'" >&2
        exit 1
    fi
else
    # 未传参时生成一份含正常请求、心跳与异常状态码的临时样本日志，便于开箱即用演示
    TMP_FILE="$(mktemp)"
    LOG_FILE="$TMP_FILE"
    cat << 'EOF' > "$LOG_FILE"
2026-11-26T10:01:01Z 10.0.0.1 GET /ping 200 2ms
2026-11-26T10:01:02Z 10.0.0.2 POST /chat 500 5012ms
2026-11-26T10:01:03Z 10.0.0.3 POST /chat 200 120ms
2026-11-26T10:01:04Z 10.0.0.4 POST /rag 429 10ms
2026-11-26T10:01:05Z 10.0.0.2 POST /rag 502 3005ms
2026-11-26T10:01:06Z 10.0.0.1 GET /ping 200 1ms
2026-11-26T10:01:07Z 10.0.0.2 POST /chat 500 4980ms
2026-11-26T10:01:08Z 10.0.0.4 POST /chat 429 12ms
2026-11-26T10:01:09Z 10.0.0.5 GET /docs 404 6ms
2026-11-26T10:01:10Z 10.0.0.2 POST /chat 500 5100ms
2026-11-26T10:01:11Z 10.0.0.6 POST /chat 503 8002ms
2026-11-26T10:01:12Z 10.0.0.3 POST /rag 200 210ms
2026-11-26T10:01:13Z 10.0.0.4 POST /rag 429 11ms
2026-11-26T10:01:14Z 10.0.0.7 POST /chat 200 95ms
2026-11-26T10:01:15Z 10.0.0.2 POST /chat 500 5040ms
2026-11-26T10:01:16Z 10.0.0.8 GET /unknown 404 4ms
EOF
    echo "[提示] 未指定日志路径，使用内置样本日志演示（可传参: $0 <log_file>）"
fi

echo "=== W7 访问日志分析报告 ($LOG_FILE) ==="

# 1. 基础总览：排除 /ping 健康检查后统计请求总数、错误数与错误率
TOTAL_RAW=$(wc -l < "$LOG_FILE")
FILTERED=$({ grep -v " /ping " "$LOG_FILE" || true; })

if [[ -z "$FILTERED" ]]; then
    echo "有效业务请求数为 0（原始日志共 ${TOTAL_RAW} 行）"
    exit 0
fi

printf '%s\n' "$FILTERED" | awk -v raw="$TOTAL_RAW" '
    {
        total++
        if ($5 >= 400) errors++
    }
    END {
        rate = (total > 0) ? (errors * 100.0 / total) : 0
        printf "原始总行数: %d | 有效业务请求(不含/ping): %d | 错误数(>=400): %d | 错误率: %.2f%%\n", raw, total, errors, rate
    }
'

print_top_errors() {
    local field_idx="$1"
    local limit="$2"
    local header="$3"
    local fmt="$4"

    echo ""
    echo "--- ${header} ---"
    printf '%s\n' "$FILTERED" \
        | awk -v col="$field_idx" '$5 >= 400 {print $col, $5}' \
        | sort \
        | uniq -c \
        | sort -nr \
        | head -n "$limit" \
        | awk -v fmt="$fmt" '{printf fmt "\n", $1, $2, $3}'
}

# 2. 核心管道：统计错误来源 (次数 | 来源IP | 状态码) TOP 10
print_top_errors 2 10 "错误来源 TOP 10 (次数 | 来源 IP | 状态码)" "%4d 次 | %-15s | %s"

# 3. 辅助定位：按接口路径汇总报错分布
print_top_errors 4 5 "高频报错接口 TOP 5 (次数 | 接口 | 状态码)" "%4d 次 | %-12s | %s"
