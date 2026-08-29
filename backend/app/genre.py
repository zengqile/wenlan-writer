from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class SectionSpec:
    key: str
    heading: str
    aliases: tuple[str, ...]
    purpose: str
    points: tuple[str, ...]
    queries: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "heading": self.heading,
            "purpose": self.purpose,
            "points": list(self.points),
            "queries": list(self.queries),
        }


@dataclass(frozen=True, slots=True)
class RuleSpec:
    id: str
    label: str
    description: str
    severity: str = "error"

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "description": self.description,
            "severity": self.severity,
        }


@dataclass(frozen=True, slots=True)
class GenreSpec:
    key: str
    label: str
    short: str
    description: str
    accent: str
    title_pattern: str
    audience: str
    tone: str
    default_length: int
    closing: str
    sections: tuple[SectionSpec, ...]
    rules: tuple[RuleSpec, ...]
    keywords: tuple[str, ...]
    sample_prompt: str
    structure_mode: str = "headings"
    opener: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "short": self.short,
            "description": self.description,
            "accent": self.accent,
            "audience": self.audience,
            "tone": self.tone,
            "default_length": self.default_length,
            "closing": self.closing,
            "sections": [section.as_dict() for section in self.sections],
            "rules": [rule.as_dict() for rule in self.rules],
            "keywords": list(self.keywords),
            "sample_prompt": self.sample_prompt,
            "structure_mode": self.structure_mode,
        }


COMMON_RULES = (
    RuleSpec("title", "标题规范", "标题应包含文种或符合该文种的惯用命名方式。", "warning"),
    RuleSpec("length", "篇幅达标", "成稿字数应处于目标篇幅的合理区间。", "warning"),
    RuleSpec("placeholder", "无占位内容", "不得残留待补充、XX、TODO 等占位内容。", "error"),
    RuleSpec("tone", "语体正式", "不得使用口语化表达、表情符号或第一人称随意表述。", "error"),
    RuleSpec("citation", "素材可溯源", "引用素材时应使用 [n] 标注，且编号必须真实存在。", "error"),
    RuleSpec("numbering", "层级序号连贯", "一级标题应使用「一、二、三」并保持连续。", "warning"),
)


GENRES: tuple[GenreSpec, ...] = (
    GenreSpec(
        key="notice",
        label="通知",
        short="部署事项、告知安排",
        description="面向下级单位或相关方部署工作、告知事项，强调依据、动作与时限。",
        accent="#0f6b5c",
        title_pattern="关于{topic}的通知",
        audience="各相关单位",
        tone="庄重、明确、可执行",
        default_length=1100,
        closing="特此通知。",
        sections=(
            SectionSpec(
                "basis",
                "一、发文缘由",
                ("发文缘由", "工作背景", "总体要求"),
                "交代政策依据、现实背景和发文目的。",
                ("引用上位政策或年度部署", "说明当前问题与工作目标", "点明本次通知的核心事项"),
                ("数字政府 政务服务 政策依据", "专项工作 部署 要求"),
            ),
            SectionSpec(
                "tasks",
                "二、主要任务",
                ("主要任务", "重点任务", "工作安排", "事项安排"),
                "把工作拆成可执行、可检查的具体动作。",
                ("明确责任主体与工作颗粒度", "给出完成时限和交付物", "区分牵头单位与配合单位"),
                ("一网通办 重点任务 分工", "政务服务 窗口 整合", "数据共享 责任清单"),
            ),
            SectionSpec(
                "requirements",
                "三、工作要求",
                ("工作要求", "保障措施", "组织保障"),
                "说明组织、机制、督导和风险控制要求。",
                ("主要负责人牵头", "建立台账与定期调度机制", "将落实情况纳入考核"),
                ("工作专班 调度 考核", "数据安全 管理制度"),
            ),
        ),
        rules=COMMON_RULES
        + (
            RuleSpec("closing", "结束语", "通知应以「特此通知」等惯用结束语收束。", "warning"),
            RuleSpec("addressee", "主送对象", "正文前应有明确的主送单位。", "warning"),
        ),
        keywords=("通知", "部署", "安排", "时限", "责任", "落实", "推进", "完成", "整合", "共享", "提升"),
        sample_prompt="推进政务服务“一网通办”提质增效，2027年一季度前完成窗口整合与数据共享",
    ),
    GenreSpec(
        key="report",
        label="工作报告",
        short="汇报进展、成效与问题",
        description="向上级机关汇报工作进展、成效、问题与下一步安排，重事实、重数据。",
        accent="#365f91",
        title_pattern="关于{topic}的报告",
        audience="上级机关",
        tone="客观、准确、有数据支撑",
        default_length=1600,
        closing="特此报告。",
        sections=(
            SectionSpec(
                "progress",
                "一、工作进展",
                ("工作进展", "基本情况", "总体情况"),
                "概述工作起点、推进节奏和总体完成度。",
                ("用时间线交代关键节点", "说明组织推进机制", "给出总体完成比例"),
                ("数字政府 年度工作 进展", "政务服务 改革 推进"),
            ),
            SectionSpec(
                "results",
                "二、主要成效",
                ("主要成效", "工作成效", "阶段性成果"),
                "用可核验的数据和案例说明成效。",
                ("选取2—3个关键指标", "给出前后对比", "补充群众或企业感受"),
                ("一网通办 办件量 压缩时限", "数据共享 调用量", "企业 群众 满意度"),
            ),
            SectionSpec(
                "problems",
                "三、存在问题",
                ("存在问题", "问题分析", "短板"),
                "实事求是说明短板及其原因。",
                ("问题要具体到环节", "区分客观约束与主观原因", "不回避关键矛盾"),
                ("数据孤岛 系统整合 问题", "基层 负担 重复填报"),
            ),
            SectionSpec(
                "next",
                "四、下一步工作",
                ("下一步", "下步工作", "工作打算"),
                "针对问题提出下一阶段目标和抓手。",
                ("明确季度目标", "列出重点项目", "提出需要上级支持的事项"),
                ("2027 工作 计划 数字政府", "人工智能 政务 场景"),
            ),
        ),
        rules=COMMON_RULES
        + (RuleSpec("closing", "结束语", "报告应以「特此报告」等惯用结束语收束。", "warning"),),
        keywords=("报告", "进展", "成效", "问题", "数据", "下一步"),
        sample_prompt="2026年数字政府建设情况，突出“一网通办”、数据共享与基层减负",
    ),
    GenreSpec(
        key="speech",
        label="讲话稿",
        short="会议发言、动员部署",
        description="面向会议现场的发言稿，要有对象感、节奏感和明确的行动号召。",
        accent="#8a5a2b",
        title_pattern="在{topic}会议上的讲话",
        audience="参会干部与相关单位",
        tone="有感染力、口语化但不失庄重",
        default_length=1800,
        closing="谢谢大家。",
        sections=(
            SectionSpec(
                "situation",
                "一、认清形势",
                ("认清形势", "形势任务", "为什么抓"),
                "回答为什么现在要做这件事。",
                ("用一组变化或对比切入", "点明上级要求", "指出窗口期与紧迫性"),
                ("人工智能 产业 发展 形势", "数字政府 改革 要求"),
            ),
            SectionSpec(
                "focus",
                "二、聚焦重点",
                ("聚焦重点", "重点任务", "抓什么"),
                "把工作重点讲成三件具体的事。",
                ("每件事给出场景和抓手", "用案例帮助理解", "明确责任主体"),
                ("算力 场景 人才 人工智能", "政务服务 场景 创新"),
            ),
            SectionSpec(
                "guarantee",
                "三、强化保障",
                ("强化保障", "保障措施", "怎么抓"),
                "讲清机制、作风和闭环。",
                ("建立清单化推进机制", "鼓励基层首创", "以结果论英雄"),
                ("专班 清单 闭环 督查", "容错 机制 改革"),
            ),
        ),
        rules=COMMON_RULES
        + (RuleSpec("closing", "结束语", "讲话稿应有自然的收束和致谢。", "warning"),),
        keywords=("讲话", "会议", "强调", "动员", "部署", "落实"),
        sample_prompt="全区人工智能产业推进会，强调算力、场景与人才三件事",
    ),
    GenreSpec(
        key="summary",
        label="工作总结",
        short="复盘全年、提炼经验",
        description="系统复盘阶段性工作，提炼做法、亮点与不足，形成可复用的经验。",
        accent="#a16207",
        title_pattern="{topic}工作总结",
        audience="本单位及上级机关",
        tone="凝练、务实、有复盘感",
        default_length=1500,
        closing="",
        sections=(
            SectionSpec(
                "overview",
                "一、总体情况",
                ("总体情况", "工作概述", "基本情况"),
                "用一段话概括全年工作的主线与总体判断。",
                ("交代工作主线", "给出总体完成情况", "点出最重要的变化"),
                ("年度 工作总结 数字政府", "改革 主线 成效"),
            ),
            SectionSpec(
                "work",
                "二、主要工作",
                ("主要工作", "重点举措", "工作开展"),
                "按板块梳理做过的关键动作。",
                ("每个板块一个做法", "说明机制如何建立", "给出落地案例"),
                ("一网通办 平台 整合", "数据治理 标准 目录", "基层 减负 报表"),
            ),
            SectionSpec(
                "highlights",
                "三、特色亮点",
                ("特色亮点", "工作亮点", "经验做法"),
                "提炼可复制、可推广的经验。",
                ("用「做法—效果」结构", "突出首创性", "给出可复用条件"),
                ("AI 政务 助手 创新", "政务服务 体验 提升"),
            ),
            SectionSpec(
                "gaps",
                "四、存在不足",
                ("存在不足", "问题不足", "短板弱项"),
                "坦诚说明尚未解决的问题。",
                ("聚焦机制性短板", "说明原因", "与控制变量结合"),
                ("数据 共享 不足", "系统 烟囱 问题"),
            ),
            SectionSpec(
                "plan",
                "五、下一步计划",
                ("下一步", "下步计划", "工作打算"),
                "提出下一阶段的三项重点。",
                ("目标可量化", "任务可落地", "责任可追踪"),
                ("2027 数字政府 计划", "人工智能 政务 应用"),
            ),
        ),
        rules=COMMON_RULES,
        keywords=("总结", "复盘", "亮点", "不足", "经验", "计划"),
        sample_prompt="2026年度数字化改革工作，包含平台整合、数据治理、场景创新",
    ),
    GenreSpec(
        key="plan",
        label="工作方案",
        short="目标、任务、步骤与保障",
        description="为专项工作提供可执行的路线图，明确目标、任务、步骤和责任。",
        accent="#0e7490",
        title_pattern="{topic}工作方案",
        audience="实施单位与配合单位",
        tone="系统、具体、可操作",
        default_length=1700,
        closing="",
        sections=(
            SectionSpec(
                "goals",
                "一、工作目标",
                ("工作目标", "总体目标", "指导思想"),
                "定义可衡量的目标与成果形态。",
                ("给出总体目标", "拆成2—3个量化指标", "明确时间边界"),
                ("试点 目标 指标 2027", "人工智能 教育 覆盖"),
            ),
            SectionSpec(
                "tasks",
                "二、重点任务",
                ("重点任务", "主要任务", "建设内容"),
                "把目标拆解为若干工作包。",
                ("每个工作包有交付物", "明确牵头与配合", "说明先后依赖"),
                ("课程 师资 平台 评价 人工智能", "政务服务 场景 建设"),
            ),
            SectionSpec(
                "steps",
                "三、实施步骤",
                ("实施步骤", "进度安排", "阶段安排"),
                "按时间轴安排启动、试点、推广和评估。",
                ("分阶段设置里程碑", "明确试点范围", "留出评估调整窗口"),
                ("试点 启动 推广 评估 时间", "项目 里程碑"),
            ),
            SectionSpec(
                "guarantee",
                "四、保障措施",
                ("保障措施", "组织保障", "工作要求"),
                "说明组织、经费、安全和评估保障。",
                ("成立工作专班", "落实经费与资源", "建立风险评估和退出机制"),
                ("专班 经费 数据安全 评估", "项目 管理 机制"),
            ),
        ),
        rules=COMMON_RULES,
        keywords=("方案", "目标", "任务", "步骤", "保障", "试点"),
        sample_prompt="中小学人工智能教育试点，覆盖课程、师资、平台与评价",
    ),
    GenreSpec(
        key="request",
        label="请示",
        short="一事一请、请求批复",
        description="就特定事项向上级请求指示或批准，强调一文一事、理由充分。",
        accent="#9f1239",
        title_pattern="关于{topic}的请示",
        audience="上级主管机关",
        tone="恳切、简明、依据充分",
        default_length=900,
        closing="妥否，请批示。",
        sections=(
            SectionSpec(
                "reason",
                "一、请示事由",
                ("请示事由", "事由", "基本情况"),
                "说明为什么必须现在请示。",
                ("交代背景与必要性", "说明前期已做工作", "点明需要批复的关键点"),
                ("专项资金 申请 背景", "项目 建设 必要性"),
            ),
            SectionSpec(
                "basis",
                "二、政策依据",
                ("政策依据", "依据", "可行性"),
                "列出政策、规划和资金管理依据。",
                ("引用文件名称与条款", "说明符合规划方向", "补充绩效预期"),
                ("专项资金 管理办法 政策", "规划 项目 依据"),
            ),
            SectionSpec(
                "items",
                "三、请示事项",
                ("请示事项", "请求事项", "申请事项"),
                "把请求写清楚：金额、用途、方式。",
                ("一事一请", "金额与用途对应", "明确资金拨付方式"),
                ("1200万 智慧园区 资金 用途", "项目 预算 明细"),
            ),
        ),
        rules=COMMON_RULES
        + (
            RuleSpec("closing", "请示语", "请示应以「妥否，请批示」等请示语收束。", "error"),
            RuleSpec("one_thing", "一文一事", "一份请示只应聚焦一个请求事项。", "warning"),
        ),
        keywords=("请示", "申请", "批复", "资金", "依据", "事项"),
        sample_prompt="申请智慧园区二期建设专项资金1200万元",
    ),
    GenreSpec(
        key="research",
        label="调研报告",
        short="现状、问题与对策",
        description="基于调查材料形成判断，问题要具体，建议要能落地。",
        accent="#4d7c0f",
        title_pattern="关于{topic}的调研报告",
        audience="决策层与相关部门",
        tone="客观、分析性、建议导向",
        default_length=1800,
        closing="",
        sections=(
            SectionSpec(
                "background",
                "一、调研背景",
                ("调研背景", "背景", "调研目的"),
                "说明调研缘起、范围和方法。",
                ("交代决策需求", "说明样本与方式", "界定报告边界"),
                ("社区养老 调研 样本", "调研 方法 座谈会"),
            ),
            SectionSpec(
                "status",
                "二、现状分析",
                ("现状分析", "现状", "基本情况"),
                "用数据和访谈呈现真实图景。",
                ("给出供需两侧数据", "呈现典型案例", "说明区域差异"),
                ("养老 设施 床位 需求", "社区 服务 覆盖"),
            ),
            SectionSpec(
                "problems",
                "三、存在问题",
                ("存在问题", "问题", "瓶颈"),
                "从现象追到机制原因。",
                ("问题分层", "指出制度性堵点", "避免泛泛而谈"),
                ("养老 设施 布局 不均", "运营 补贴 机制"),
            ),
            SectionSpec(
                "suggestions",
                "四、对策建议",
                ("对策建议", "建议", "工作建议"),
                "提出可执行、可分期的建议。",
                ("短期与中长期结合", "明确责任单位", "给出试点建议"),
                ("社区 养老 建议 试点", "财政 补贴 社会力量"),
            ),
        ),
        rules=COMMON_RULES,
        keywords=("调研", "现状", "问题", "建议", "样本", "数据"),
        sample_prompt="社区养老服务设施布局与供需匹配",
    ),
    GenreSpec(
        key="press",
        label="新闻稿",
        short="导语、事实、背景",
        description="面向公众的事实传播稿，导语先声夺人，主体用事实说话。",
        accent="#b45309",
        title_pattern="{topic}",
        audience="社会公众与媒体",
        tone="客观、鲜活、少形容词",
        default_length=800,
        closing="",
        sections=(
            SectionSpec(
                "lead",
                "导语",
                ("导语",),
                "用一句话交代最重要的事实。",
                ("时间、地点、人物、事件", "突出最新变化", "避免评价先行"),
                ("一网通办 上线 企业 开办", "新闻 发布"),
            ),
            SectionSpec(
                "body",
                "主体",
                ("主体", "事实", "现场"),
                "用细节和引语支撑导语。",
                ("给出关键数据", "引用当事人原话", "说明办理流程"),
                ("企业 开办 半日 办结", "窗口 服务 体验"),
            ),
            SectionSpec(
                "context",
                "背景",
                ("背景", "延伸", "链接"),
                "补充政策背景和后续安排。",
                ("交代改革脉络", "说明覆盖范围", "给出下一步时间表"),
                ("一网通办 改革 历程", "2027 目标"),
            ),
        ),
        rules=tuple(rule for rule in COMMON_RULES if rule.id != "numbering"),
        keywords=("新闻", "导语", "现场", "发布", "记者", "据悉"),
        sample_prompt="北辰区“一网通办”3.0上线，企业开办实现半日办结",
        structure_mode="paragraphs",
        opener="本报讯",
    ),
)

GENRE_MAP = {genre.key: genre for genre in GENRES}
DEFAULT_GENRE = "notice"


def get_genre(key: str | None) -> GenreSpec:
    return GENRE_MAP.get((key or "").strip(), GENRE_MAP[DEFAULT_GENRE])


def detect_genre(text: str, fallback: str = DEFAULT_GENRE) -> tuple[str, float]:
    """Lightweight, explainable genre router used before the LLM sees the request."""

    normalized = (text or "").lower()
    scores: dict[str, float] = {}
    for genre in GENRES:
        score = 0.0
        for keyword in genre.keywords:
            if keyword and keyword in normalized:
                score += 2.5 if keyword == genre.label else 1.0
        for pattern in _TITLE_HINTS.get(genre.key, ()):
            if re.search(pattern, normalized):
                score += 3.0
        scores[genre.key] = score
    best = max(scores, key=scores.get)
    if scores[best] <= 0:
        return fallback, 0.35
    total = sum(scores.values()) or 1.0
    confidence = min(0.96, 0.52 + (scores[best] / total) * 0.42)
    return best, round(confidence, 2)


_TITLE_HINTS = {
    "notice": (r"通知", r"部署", r"印发", r"(推进|完成|整合|提升).{0,20}(工作|事项|任务)"),
    "report": (r"报告", r"汇报", r"情况报告"),
    "speech": (r"讲话", r"发言", r"致辞"),
    "summary": (r"总结", r"复盘"),
    "plan": (r"方案", r"计划", r"规划"),
    "request": (r"请示", r"申请", r"批复"),
    "research": (r"调研", r"调查", r"研究"),
    "press": (r"新闻", r"通稿", r"发布"),
}


def make_title(genre_key: str, topic: str) -> str:
    topic = re.sub(r"^关于", "", (topic or "").strip()).rstrip("。.!！")
    if not topic:
        topic = "有关工作"
    genre = get_genre(genre_key)
    if genre.key == "press":
        return topic if len(topic) <= 34 else topic[:34]
    title = genre.title_pattern.format(topic=topic)
    if len(title) > 48:
        title = title[:47] + "…"
    return title


def genre_payload() -> list[dict[str, Any]]:
    return [genre.as_dict() for genre in GENRES]
