from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field


class JobRecord(BaseModel):
    platform: str
    search_keyword: str = ""
    title: str = ""
    company_name: str = ""
    city: str = ""
    salary: str = ""
    salary_months: str = ""
    experience_requirement: str = ""
    education_requirement: str = ""
    company_industry: str = ""
    company_size: str = ""
    job_link: str = ""
    responsibilities_text: str = ""
    requirements_text: str = ""
    raw_text: str = ""
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class NormalizedJobRow(BaseModel):
    index: int
    platform: str
    search_keyword: str
    title: str
    company_name: str
    city: str
    salary: str
    salary_months: str
    experience_requirement: str
    education_requirement: str
    company_industry: str
    company_size: str
    job_link: str
    is_b2b_or_platform: str
    is_ai_related: str
    ai_direction: str
    data_skill_requirement: str
    technical_background_requirement: str
    industry_experience_requirement: str
    responsibilities_text: str
    requirements_text: str
    candidate_fit_grade: str
    notes: str

    def to_template_row(self) -> dict[str, str | int]:
        return {
            "序号": self.index,
            "平台": self.platform,
            "搜索关键词": self.search_keyword,
            "职位名称": self.title,
            "公司名称": self.company_name,
            "城市": self.city,
            "薪资": self.salary,
            "薪资月数": self.salary_months,
            "经验要求": self.experience_requirement,
            "学历要求": self.education_requirement,
            "公司行业": self.company_industry,
            "公司规模": self.company_size,
            "岗位链接": self.job_link,
            "是否B端/平台": self.is_b2b_or_platform,
            "是否AI相关": self.is_ai_related,
            "AI方向（LLM/AIGC/Agent等）": self.ai_direction,
            "是否要求数据能力（SQL/指标）": self.data_skill_requirement,
            "是否要求技术背景": self.technical_background_requirement,
            "是否要求行业经验": self.industry_experience_requirement,
            "岗位职责原文": self.responsibilities_text,
            "任职要求原文": self.requirements_text,
            "你的初判（A/B/C）": self.candidate_fit_grade,
            "备注": self.notes,
        }


@dataclass
class CrawlContext:
    platform: str
    city: str
    keywords: list[str] = field(default_factory=list)
    max_pages: int = 3
    headful: bool = False
    fetch_detail: bool = False
    debug_html_dir: str = ""
    detail_delay_ms: int = 1200
    detail_delay_jitter_ms: int = 800
    keep_browser_open: bool = False
