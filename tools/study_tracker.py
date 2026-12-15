#!/usr/bin/env python3
"""
软考高级·系统架构设计师 备考命令行助手 (零外部依赖)
功能：
  1. status       查看距离 2027 年上半年目标考期倒计时、当前周次与计划进度
  2. checkin      记录每日有效学习时长与学习内容（累计目标 350 小时）
  3. quiz         高频易错知识点随机抽测（支持交互刷题或预览模式）
  4. essay-check  机考论文草稿体检（校验摘要/正文字数、架构师视角与量化指标）
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import re
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
PROGRESS_FILE = ROOT_DIR / ".study_progress.json"
SCHEDULE_FILE = ROOT_DIR / "00-备考规划与考情分析" / "02-22周全程备考时间表与打卡清单.md"

DEFAULT_START_DATE = dt.date(2026, 12, 14)
DEFAULT_EXAM_DATE = dt.date(2027, 5, 22)
TARGET_HOURS = 350.0

WEEK_PHASES = [
    (1, 5, "第一阶段：基础扫盲（硬件/OS/SE/DB/网安/运筹学）"),
    (6, 8, "第二阶段：专项精练（易错题/12类计算题/错题闭环）"),
    (9, 12, "第三阶段：架构进阶（架构风格/质量属性/ATAM/云原生/演化）"),
    (13, 17, "第四阶段：案例与论文高阶（案例模板/母项目/6篇论文实战）"),
    (18, 20, "第五阶段：真题复盘与全真机考模拟"),
    (21, 23, "第六阶段：考前冲刺、口诀速记、官方模拟实操与决胜考场"),
]

QUIZ_BANK: list[dict[str, Any]] = [
    {
        "topic": "计算机组成",
        "q": "某指令流水线分为 3 段，耗时分别为 2ns、4ns、3ns，连续执行 50 条指令的理论执行总时间为？",
        "options": ["A. 205ns", "B. 200ns", "C. 209ns", "D. 159ns"],
        "ans": "A",
        "exp": "流水线周期 Δt = max(2,4,3) = 4ns；理论总时间 = (2+4+3) + (50-1)×4 = 9 + 196 = 205ns。",
    },
    {
        "topic": "操作系统",
        "q": "某系统有 4 个并发进程，每个进程最多需要 5 台同类设备，不发生死锁至少需要多少台设备？",
        "options": ["A. 16", "B. 17", "C. 20", "D. 21"],
        "ans": "B",
        "exp": "最小不死锁资源数 R_min = n×(k-1) + 1 = 4×(5-1) + 1 = 17。",
    },
    {
        "topic": "操作系统",
        "q": "以下哪种页面置换算法可能出现 Belady 异常（分配物理块变多但缺页率反而上升）？",
        "options": ["A. OPT", "B. LRU", "C. FIFO", "D. LFU"],
        "ans": "C",
        "exp": "FIFO 不具备栈式算法性质，是唯一常考会出现 Belady 异常的页面置换算法。",
    },
    {
        "topic": "嵌入式 RTOS",
        "q": "解决实时操作系统中“优先级反转”问题的两大经典机制是？",
        "options": [
            "A. 时间片轮转与多级反馈队列",
            "B. 优先级继承与优先级天花板",
            "C. 最短作业优先与高响应比优先",
            "D. 禁止抢占与单线程轮询",
        ],
        "ans": "B",
        "exp": "低优先级任务持有高优先级任务所需资源锁并被中优先级抢占即引发优先级反转，靠优先级继承或优先级天花板解决。",
    },
    {
        "topic": "软件工程",
        "q": "在软件生命周期维护阶段中，占比最高（约 50% 以上）、响应新功能需求与性能优化的维护类型是？",
        "options": ["A. 改正性维护", "B. 适应性维护", "C. 完善性维护", "D. 预防性维护"],
        "ans": "C",
        "exp": "完善性维护占比最高；改正性是修 Bug，适应性是适配环境/政策变更，预防性是主动重构提升可维护性。",
    },
    {
        "topic": "UML 建模",
        "q": "在 UML 用例图中，关于 <<extend>>（扩展）关系的描述正确的是？",
        "options": [
            "A. 必选执行，基用例指向扩展用例",
            "B. 可选/条件触发，扩展用例指向基用例",
            "C. 可选/条件触发，基用例指向扩展用例",
            "D. 表示两个参与者之间的继承关系",
        ],
        "ans": "B",
        "exp": "高频陷阱！<<include>> 为必选且基→被包含；<<extend>> 为可选/异常且箭头方向为扩展用例→基用例。",
    },
    {
        "topic": "数据库设计",
        "q": "在数据库三级封锁协议中，可以彻底防止“丢失修改”和“脏读”，但仍可能发生“不可重复读”的是？",
        "options": ["A. 一级封锁协议", "B. 二级封锁协议", "C. 三级封锁协议", "D. 乐观锁协议"],
        "ans": "B",
        "exp": "一级防丢改；二级加 S 锁读完即释放，防脏读但可能不可重复读；三级 S 锁保持至事务结束，防不可重复读。",
    },
    {
        "topic": "信息安全",
        "q": "甲向乙发送数字签名报文时，签名与验签分别使用的密钥是？",
        "options": [
            "A. 甲公钥签名，甲私钥验签",
            "B. 甲私钥签名，甲公钥验签",
            "C. 乙公钥签名，乙私钥验签",
            "D. 乙私钥签名，乙公钥验签",
        ],
        "ans": "B",
        "exp": "数字签名用发送方私钥签（确保抗抵赖）、接收方用发送方公钥验；数字信封才用接收方公钥加密对称密钥。",
    },
    {
        "topic": "知识产权法规",
        "q": "依据我国现行《专利法》，发明专利、实用新型专利、外观设计专利的保护期限分别为？",
        "options": [
            "A. 20年、10年、10年",
            "B. 20年、10年、15年",
            "C. 20年、15年、15年",
            "D. 50年、20年、10年",
        ],
        "ans": "B",
        "exp": "2021 年新版专利法已将外观设计专利保护期由 10 年延长至 15 年（均自申请日起算）。",
    },
    {
        "topic": "知识产权法规",
        "q": "A 公司委托 B 软件公司定制开发系统，但双方合同未约定软件著作权归属，则著作权依法归？",
        "options": ["A. A 公司", "B. B 软件公司", "C. 双方共有", "D. 归主要编写代码的自然人"],
        "ans": "B",
        "exp": "委托开发软件无明确约定时，著作权归受托人（开发方 B 公司）。",
    },
    {
        "topic": "架构风格",
        "q": "在 C2 软件架构风格中，构件通过连接件进行异步消息通信时必须遵守的方向约束是？",
        "options": [
            "A. 请求向下，通知向上",
            "B. 请求向上，通知向下",
            "C. 构件间可直接同步互相调用",
            "D. 所有消息均需先写入中央关系数据库",
        ],
        "ans": "B",
        "exp": "C2 风格核心铁律：请求消息（Request）向上传递，通知消息（Notification）向下传递，构件不直接通信。",
    },
    {
        "topic": "质量属性与战术",
        "q": "“将业务规则外置至配置中心，实现不重新编译发布即在线热生效”最直接体现的可修改性战术是？",
        "options": ["A. 维持数据多副本", "B. 主动冗余", "C. 推迟绑定时间", "D. 审计追踪"],
        "ans": "C",
        "exp": "配置文件/配置中心、运行时注册、多态与插件化均属于可修改性战术中的“推迟绑定时间”。",
    },
    {
        "topic": "架构评估",
        "q": "在 ATAM 与 CBAM 架构评估方法中，明确引入财务成本收益模型（ROI / 收益成本比）进行架构策略决策的是？",
        "options": ["A. SAAM", "B. ATAM", "C. CBAM", "D. DSSA"],
        "ans": "C",
        "exp": "SAAM 偏单一可修改性；ATAM 关注多质量属性权衡与效用树；CBAM 构建在 ATAM 之上并量化经济成本收益。",
    },
    {
        "topic": "遗留系统演化",
        "q": "根据遗留系统演化四象限模型，针对“高业务价值、低技术水平”的核心老旧系统应采取的策略是？",
        "options": ["A. 淘汰策略", "B. 继承策略", "C. 集成策略", "D. 改造策略"],
        "ans": "B",
        "exp": "官方教材标准四象限：高业务+高技术=改造；高业务+低技术=继承（完全兼容遗留系统功能与数据模型，新老并行平滑过渡）；低业务+高技术=集成；低业务+低技术=淘汰。",
    },
    {
        "topic": "大数据与云原生",
        "q": "相比 Lambda 架构，Kappa 架构最核心的演进优化是？",
        "options": [
            "A. 彻底取消消息队列，仅用离线 T+1 批处理",
            "B. 去除批处理层，统一使用流计算引擎并通过消息日志重放处理历史重算",
            "C. 要求每套业务必须同时编写 Spark 与 Flink 两套独立代码",
            "D. 仅支持结构化强事务关系型表写入",
        ],
        "ans": "B",
        "exp": "Kappa 架构消除批流两套代码与口径不一致痛点，依托 Kafka 长期留存事件流 + Flink 统一流批计算。",
    },
    {
        "topic": "前沿架构热点",
        "q": "六边形架构（端口与适配器架构）能够实现核心领域与底层数据库彻底解耦的根本面向对象设计原则是？",
        "options": [
            "A. 依赖反转原则（DIP）",
            "B. 公共耦合原则",
            "C. 浴盆曲线原则",
            "D. 悲观锁原则",
        ],
        "ans": "A",
        "exp": "六边形架构通过依赖反转原则，让外层基础设施适配器依赖并实现内层核心领域定义的端口接口。",
    },
]


def load_progress() -> dict[str, Any]:
    if PROGRESS_FILE.exists():
        try:
            return json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {
        "exam_date": DEFAULT_EXAM_DATE.isoformat(),
        "start_date": DEFAULT_START_DATE.isoformat(),
        "logs": [],
        "quiz_history": [],
    }


def save_progress(data: dict[str, Any]) -> None:
    PROGRESS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def parse_schedule_checkboxes() -> tuple[int, int]:
    if not SCHEDULE_FILE.exists():
        return 0, 0
    text = SCHEDULE_FILE.read_text(encoding="utf-8")
    done = len(re.findall(r"^- \[x\] ", text, flags=re.MULTILINE | re.IGNORECASE))
    todo = len(re.findall(r"^- \[ \] ", text, flags=re.MULTILINE))
    return done, done + todo


def get_phase_desc(week_num: int) -> str:
    for start_w, end_w, desc in WEEK_PHASES:
        if start_w <= week_num <= end_w:
            return desc
    if week_num < 1:
        return "预热启动期"
    return "临考冲刺期"


def cmd_status(args: argparse.Namespace) -> int:
    data = load_progress()
    if args.exam_date:
        dt.date.fromisoformat(args.exam_date)  # validate ISO format
        data["exam_date"] = args.exam_date
        save_progress(data)

    today = dt.date.today()
    exam_date = dt.date.fromisoformat(data["exam_date"])
    start_date = dt.date.fromisoformat(data.get("start_date", DEFAULT_START_DATE.isoformat()))

    days_left = (exam_date - today).days
    week_num = ((today - start_date).days // 7) + 1
    done_weeks, total_weeks = parse_schedule_checkboxes()
    total_minutes = sum(int(item.get("minutes", 0)) for item in data.get("logs", []))
    total_hours = total_minutes / 60.0
    hour_pct = min(100.0, (total_hours / TARGET_HOURS) * 100.0)

    print("=" * 64)
    print("  软考高级 · 系统架构设计师 备考驾驶舱")
    print("=" * 64)
    print(f"  当前日期       : {today.isoformat()}")
    print(f"  目标考期       : {exam_date.isoformat()}（预计 2027年上半年）")
    print(f"  距离考试倒计时 : {days_left} 天（约 {max(0.0, days_left / 7.0):.1f} 周）")
    week_label = f"第 W{week_num} 周" if week_num >= 1 else "开课预热期"
    print(f"  当前备考周次   : {week_label} — {get_phase_desc(week_num)}")
    print("-" * 64)
    print(f"  周计划勾选进度 : {done_weeks} / {total_weeks} 周已完成")
    print(f"  累计有效学时   : {total_hours:.1f} / {TARGET_HOURS:.0f} 小时 ({hour_pct:.1f}%)")
    if data.get("logs"):
        last = data["logs"][-1]
        print(f"  最近一次打卡   : {last['date']} | {last['minutes']} 分钟 | {last['note']}")
    else:
        print("  最近一次打卡   : 暂无记录（运行 `python3 tools/study_tracker.py checkin -m 90 -n \"第1周导学\"` 开始）")
    print("=" * 64)
    return 0


def cmd_checkin(args: argparse.Namespace) -> int:
    if args.minutes <= 0:
        print("错误：学习时长必须大于 0 分钟。", file=sys.stderr)
        return 1
    data = load_progress()
    entry = {
        "date": dt.date.today().isoformat(),
        "minutes": args.minutes,
        "note": args.note.strip() or "常规备考学习",
    }
    data.setdefault("logs", []).append(entry)
    save_progress(data)
    total_h = sum(int(x["minutes"]) for x in data["logs"]) / 60.0
    print(f"[打卡成功] {entry['date']} +{entry['minutes']} 分钟：{entry['note']}")
    print(f"[累计进度] 总有效学时已达 {total_h:.1f} / {TARGET_HOURS:.0f} 小时！")
    return 0


def cmd_quiz(args: argparse.Namespace) -> int:
    count = max(1, min(args.number, len(QUIZ_BANK)))
    rng = random.Random(args.seed) if args.seed is not None else random.SystemRandom()
    questions = rng.sample(QUIZ_BANK, count)

    if args.preview:
        print(f"=== 高频易错随机自测（预览模式，共 {count} 题）===\n")
        for idx, q in enumerate(questions, 1):
            print(f"[{idx}/{count}] ({q['topic']}) {q['q']}")
            for opt in q["options"]:
                print(f"    {opt}")
            print(f"    -> 参考答案：{q['ans']} | 解析：{q['exp']}\n")
        return 0

    correct = 0
    print(f"=== 高频易错随机自测（交互模式，共 {count} 题；输入 A/B/C/D 或 q 退出）===\n")
    for idx, q in enumerate(questions, 1):
        print(f"[{idx}/{count}] ({q['topic']}) {q['q']}")
        for opt in q["options"]:
            print(f"    {opt}")
        while True:
            ans = input("你的答案 (A/B/C/D): ").strip().upper()
            if ans == "Q":
                print("已退出本次测验。")
                return 0
            if ans in {"A", "B", "C", "D"}:
                break
            print("请输入 A、B、C、D 或 Q。")
        if ans == q["ans"]:
            correct += 1
            print(f"  ✓ 正确！解析：{q['exp']}\n")
        else:
            print(f"  ✗ 答错！正确答案是 {q['ans']}。解析：{q['exp']}\n")

    score_pct = (correct / count) * 100.0
    print("=" * 56)
    print(f"测验结束：答对 {correct}/{count} 题（正确率 {score_pct:.1f}%）")
    data = load_progress()
    data.setdefault("quiz_history", []).append(
        {"date": dt.date.today().isoformat(), "correct": correct, "total": count}
    )
    save_progress(data)
    return 0


def count_zh_and_words(text: str) -> int:
    # Remove markdown formatting syntax & code fences for word-count estimate (excluding punctuation)
    cleaned = re.sub(r"```[\s\S]*?```", "", text)
    cleaned = re.sub(r"[#>*`|_\-\[\]()]", "", cleaned)
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", cleaned))
    en_words = len(re.findall(r"[A-Za-z0-9]+", cleaned))
    return zh_chars + en_words


def count_cbt_chars(text: str) -> int:
    # Estimate official CBT editor character count (including Chinese/ASCII punctuation, excluding whitespace & markdown fences)
    cleaned = re.sub(r"```[\s\S]*?```", "", text)
    cleaned = re.sub(r"(?m)^\s*#{1,6}\s*", "", cleaned)
    cleaned = re.sub(r"[*`|>]", "", cleaned)
    cleaned = re.sub(r"\s+", "", cleaned)
    return len(cleaned)


def cmd_essay_check(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.exists():
        print(f"错误：找不到论文文件 {path}", file=sys.stderr)
        return 1

    raw = path.read_text(encoding="utf-8")

    # Try to split abstract and body by markdown heading or standalone 【摘要】/摘要： line
    abstract_text = ""
    body_text = raw
    m_abs = re.search(
        r"(?:^|\n)(?:#{1,4}\s*【?摘要】?|【摘要】|摘要[：:])[^\n]*\n([\s\S]*?)(?=\n#{1,4}\s*.*?(正文|一、)|\n---|\Z)",
        raw,
    )
    if m_abs:
        abstract_text = m_abs.group(1).strip()
        m_body = re.search(
            r"(\n#{1,4}\s*.*?(正文|一、)[\s\S]*?)(?=\n##\s*(?:逐段阅卷|Part B)|\Z)",
            raw,
        )
        if m_body:
            body_text = m_body.group(1)

    abs_len = count_zh_and_words(abstract_text) if abstract_text else 0
    abs_cbt_len = count_cbt_chars(abstract_text) if abstract_text else 0
    body_len = count_zh_and_words(body_text)
    body_cbt_len = count_cbt_chars(body_text)
    total_len = count_zh_and_words(raw)
    total_cbt_len = count_cbt_chars(raw)

    checks = [
        ("角色定位（系统架构设计师）", bool(re.search(r"系统架构设计师|架构师", raw))),
        ("架构权衡意识（权衡/对比/取舍）", bool(re.search(r"权衡|Trade-off|对比|取舍|候选方案", raw, re.I))),
        ("官方架构术语（质量属性/战术/风格/ATAM）", bool(re.search(r"质量属性|战术|架构风格|ATAM|敏感点|权衡点|可用性|可修改性", raw))),
        ("量化成果数据（QPS/TPS/ms/SLA/%）", bool(re.search(r"\d+\s*(ms|毫秒|QPS|TPS|%|万|亿)|99\.\d+%", raw, re.I))),
        ("故障复盘与总结反思（难题/不足/演进）", bool(re.search(r"不足|反思|后续演进|踩坑|难题|故障", raw))),
    ]

    print("=" * 64)
    print(f"  机考论文体检报告：{path.name}")
    print("=" * 64)
    if abs_len > 0:
        if 260 <= abs_cbt_len <= 360:
            abs_status = "✓ 优秀"
        elif abs_cbt_len < 260:
            abs_status = "! 偏短"
        elif abs_cbt_len <= 400:
            abs_status = "! 略长(注意不超过400字上限)"
        else:
            abs_status = "✗ 超长(可能超出机考摘要框上限!)"
        print(f"  摘要机考字符数 : {abs_cbt_len} 字（不含标点约 {abs_len} 词） [{abs_status}]（推荐 300–350 字含标点）")
    else:
        print("  摘要检测       : 未识别到独立“摘要”标题段落（请确保机考单独填写约 300 字摘要）")

    if body_len < 2000:
        body_status = "✗ 过短(高危挂科!)"
    elif body_len < 2200:
        body_status = "! 偏短(建议扩充至2400字以上)"
    elif body_len <= 3100:
        body_status = "✓ 达标"
    else:
        body_status = "! 偏长/注意打字时间"
    print(f"  正文有效字数   : {body_len} 词（机考含标点约 {body_cbt_len} 字） [{body_status}]（推荐 2400–2800 字）")
    print(f"  全文总计字数   : {total_len} 词（机考含标点约 {total_cbt_len} 字）")
    print("-" * 64)
    print("  架构师高分要素检查：")
    passed = 0
    for label, ok in checks:
        mark = "✓" if ok else "✗"
        if ok:
            passed += 1
        print(f"    [{mark}] {label}")
    print("-" * 64)
    print(f"  综合就绪度评估 : 要素命中 {passed}/{len(checks)}")
    print("=" * 64)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="软考高级·系统架构设计师 备考命令行助手",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="查看考试倒计时、当前周次与备考总进度")
    p_status.add_argument("--exam-date", help="自定义目标考期 (YYYY-MM-DD，默认 2027-05-22)")
    p_status.set_defaults(func=cmd_status)

    p_check = sub.add_parser("checkin", help="记录今日学习打卡")
    p_check.add_argument("-m", "--minutes", type=int, required=True, help="有效学习分钟数")
    p_check.add_argument("-n", "--note", default="", help="学习内容简述")
    p_check.set_defaults(func=cmd_checkin)

    p_quiz = sub.add_parser("quiz", help="随机抽测高频易错题")
    p_quiz.add_argument("-n", "--number", type=int, default=5, help="抽题数量（默认 5）")
    p_quiz.add_argument("--preview", action="store_true", help="非交互预览模式（同时输出解析）")
    p_quiz.add_argument("--seed", type=int, default=None, help="随机种子（可选）")
    p_quiz.set_defaults(func=cmd_quiz)

    p_essay = sub.add_parser("essay-check", help="检查论文草稿字数、摘要及高分架构要素")
    p_essay.add_argument("file", help="待检测的 Markdown/文本论文路径")
    p_essay.set_defaults(func=cmd_essay_check)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
