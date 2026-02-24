from __future__ import annotations

from ..models import CrawlContext, JobRecord
from .base import BaseAdapter


class MockAdapter(BaseAdapter):
    def crawl(self, context: CrawlContext) -> list[JobRecord]:
        keyword = context.keywords[0] if context.keywords else "AI产品经理"
        return [
            JobRecord(
                platform=context.platform or "mock",
                search_keyword=keyword,
                title="AI产品经理（企业服务平台）",
                company_name="示例科技",
                city=context.city or "成都",
                salary="20-35K",
                salary_months="14",
                experience_requirement="3-5年",
                education_requirement="本科",
                company_industry="企业服务/SaaS",
                company_size="100-499人",
                job_link="https://example.com/job/1",
                responsibilities_text="负责企业知识库与智能问答平台产品规划，推进大模型应用落地，协同研发上线。",
                requirements_text="有B端产品经验，了解大模型/Prompt/RAG，具备基础SQL与数据分析能力优先，有技术背景加分。",
            ),
            JobRecord(
                platform=context.platform or "mock",
                search_keyword=keyword,
                title="数据产品经理（策略平台）",
                company_name="某工业软件公司",
                city=context.city or "成都",
                salary="18-28K",
                salary_months="13",
                experience_requirement="3-5年",
                education_requirement="本科",
                company_industry="工业互联网",
                company_size="500-999人",
                job_link="https://example.com/job/2",
                responsibilities_text="负责策略平台需求分析与版本规划，建设配置化规则能力，支持业务运营。",
                requirements_text="熟悉平台化产品设计，能够进行指标体系设计，SQL能力优先，有能源/工业行业经验者优先。",
            ),
        ]

