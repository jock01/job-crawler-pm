from __future__ import annotations

import re
from typing import Iterable

from .models import JobRecord, NormalizedJobRow


AI_KEYWORDS = [
    "ai",
    "aigc",
    "大模型",
    "llm",
    "智能体",
    "agent",
    "机器学习",
    "深度学习",
    "rag",
    "prompt",
]

B2B_PLATFORM_KEYWORDS = [
    "b端",
    "to b",
    "saas",
    "平台",
    "中台",
    "后台",
    "管理系统",
    "企业服务",
    "内部系统",
    "工作台",
    "多租户",
    "配置化",
]

DATA_SKILL_KEYWORDS = [
    "sql",
    "数据分析",
    "指标",
    "埋点",
    "ab测试",
    "a/b",
    "bi",
    "漏斗",
]

TECH_BACKGROUND_KEYWORDS = [
    "技术背景",
    "开发经验",
    "研发背景",
    "计算机相关",
    "java",
    "python",
    "算法",
    "技术理解",
]

INDUSTRY_KEYWORDS = {
    "能源/电力": ["电力", "电网", "能源", "新能源", "电气"],
    "工业制造": ["工业", "制造", "工厂", "设备", "iot", "工业互联网"],
    "金融": ["金融", "银行", "保险", "证券"],
    "医疗": ["医疗", "医院", "医药"],
}

AI_DIRECTION_RULES = [
    ("智能体", ["智能体", "agent"]),
    ("大模型应用", ["大模型", "llm", "rag", "prompt"]),
    ("AIGC", ["aigc", "生成式", "文生文", "文生图"]),
    ("数据智能", ["数据智能", "推荐", "策略", "画像"]),
]


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip().lower()


def _contains_any(text: str, keywords: Iterable[str]) -> bool:
    return any(keyword in text for keyword in keywords)


def detect_ai_direction(text: str) -> str:
    lower = _normalize_text(text)
    for label, keys in AI_DIRECTION_RULES:
        if _contains_any(lower, keys):
            return label
    return "未明确"


def classify_level(text: str, keywords: Iterable[str]) -> str:
    lower = _normalize_text(text)
    if not _contains_any(lower, keywords):
        return "无"
    if any(k in lower for k in ["必须", "熟练", "精通", "必备", "有经验优先"]):
        return "明确要求"
    return "基础"


def classify_tech_requirement(text: str) -> str:
    lower = _normalize_text(text)
    if not _contains_any(lower, TECH_BACKGROUND_KEYWORDS):
        return "无"
    if any(k in lower for k in ["开发经验", "研发背景", "算法背景", "计算机相关专业"]):
        return "明确要求"
    return "加分"


def classify_industry_requirement(text: str) -> str:
    lower = _normalize_text(text)
    matched = [name for name, keys in INDUSTRY_KEYWORDS.items() if _contains_any(lower, keys)]
    if not matched:
        return "无"
    if any(k in lower for k in ["行业经验", "优先", "背景优先", "有相关经验者优先"]):
        return f"加分（{matched[0]}）"
    return f"明确要求（{matched[0]}）"


def normalize_job(record: JobRecord, index: int) -> NormalizedJobRow:
    merged_text = " ".join(
        [
            record.title,
            record.responsibilities_text,
            record.requirements_text,
            record.raw_text,
            record.company_industry,
        ]
    )
    merged_lower = _normalize_text(merged_text)

    is_ai_related = "是" if _contains_any(merged_lower, AI_KEYWORDS) else "否"
    is_b2b_or_platform = "是" if _contains_any(merged_lower, B2B_PLATFORM_KEYWORDS) else "否"
    ai_direction = detect_ai_direction(merged_text) if is_ai_related == "是" else "未明确"
    data_req = classify_level(merged_text, DATA_SKILL_KEYWORDS)
    tech_req = classify_tech_requirement(merged_text)
    industry_req = classify_industry_requirement(merged_text)

    return NormalizedJobRow(
        index=index,
        platform=record.platform,
        search_keyword=record.search_keyword,
        title=record.title,
        company_name=record.company_name,
        city=record.city,
        salary=record.salary,
        salary_months=record.salary_months,
        experience_requirement=record.experience_requirement,
        education_requirement=record.education_requirement,
        company_industry=record.company_industry,
        company_size=record.company_size,
        job_link=record.job_link,
        is_b2b_or_platform=is_b2b_or_platform,
        is_ai_related=is_ai_related,
        ai_direction=ai_direction,
        data_skill_requirement=data_req,
        technical_background_requirement=tech_req,
        industry_experience_requirement=industry_req,
        responsibilities_text=record.responsibilities_text,
        requirements_text=record.requirements_text,
        candidate_fit_grade="",
        notes="",
    )


def normalize_jobs(records: list[JobRecord]) -> list[NormalizedJobRow]:
    return [normalize_job(record, index=i + 1) for i, record in enumerate(records)]

