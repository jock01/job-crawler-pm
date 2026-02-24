from typing import List, Optional
import re

from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker, Session

from .models import Base, Job, CrawlHistory
from ..models import JobRecord, NormalizedJobRow


class Database:
    def __init__(self, db_url: str = "mysql+pymysql://root:your_password@localhost:3306/job_crawler"):
        """
        初始化数据库连接

        参数：
            db_url: 数据库连接字符串
                   格式: mysql+pymysql://用户名:密码@主机:端口/数据库名
                   示例: mysql+pymysql://root:123456@localhost:3306/job_crawler
        """
        self.engine = create_engine(db_url, echo=False, pool_pre_ping=True)
        self.SessionLocal = sessionmaker(bind=self.engine)

    def init_tables(self):
        """创建所有表（如果不存在）"""
        Base.metadata.create_all(self.engine)

    def get_session(self) -> Session:
        """获取数据库会话"""
        return self.SessionLocal()

    def save_job(self, job_record: JobRecord, normalized: NormalizedJobRow) -> bool:
        """
        保存单条职位记录

        返回：
            True: 新增成功
            False: 已存在（跳过）
        """
        session = self.get_session()
        try:
            # 检查是否已存在
            existing = session.query(Job).filter_by(job_link=job_record.job_link).first()
            if existing:
                # 更新详情（如果之前没有详情）
                if not existing.is_detail_fetched and job_record.responsibilities_text:
                    existing.responsibilities_text = job_record.responsibilities_text
                    existing.requirements_text = job_record.requirements_text
                    existing.is_detail_fetched = True
                    existing.is_ai_related = normalized.is_ai_related == "是"
                    existing.is_b2b_or_platform = normalized.is_b2b_or_platform == "是"
                    existing.ai_direction = normalized.ai_direction
                    existing.data_skill_requirement = normalized.data_skill_requirement
                    existing.technical_background_requirement = normalized.technical_background_requirement
                    existing.industry_experience_requirement = normalized.industry_experience_requirement
                    session.commit()
                return False

            # 解析薪资范围
            salary_min, salary_max = self._parse_salary(job_record.salary)

            # 新增记录
            job = Job(
                platform=job_record.platform,
                job_link=job_record.job_link,
                title=job_record.title,
                company_name=job_record.company_name,
                city=job_record.city,
                salary=job_record.salary,
                salary_months=job_record.salary_months,
                salary_min=salary_min,
                salary_max=salary_max,
                experience_requirement=job_record.experience_requirement,
                education_requirement=job_record.education_requirement,
                company_industry=job_record.company_industry,
                company_size=job_record.company_size,
                responsibilities_text=job_record.responsibilities_text,
                requirements_text=job_record.requirements_text,
                is_ai_related=normalized.is_ai_related == "是",
                is_b2b_or_platform=normalized.is_b2b_or_platform == "是",
                ai_direction=normalized.ai_direction,
                data_skill_requirement=normalized.data_skill_requirement,
                technical_background_requirement=normalized.technical_background_requirement,
                industry_experience_requirement=normalized.industry_experience_requirement,
                search_keyword=job_record.search_keyword,
                is_detail_fetched=bool(job_record.responsibilities_text),
            )
            session.add(job)
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            print(f"[ERROR] 保存职位失败: {e}")
            return False
        finally:
            session.close()

    def save_jobs_batch(self, job_records: List[JobRecord], normalized_rows: List[NormalizedJobRow]) -> dict:
        """
        批量保存职位

        返回：
            {"new": 10, "updated": 5, "skipped": 2}
        """
        stats = {"new": 0, "updated": 0, "skipped": 0}
        for record, normalized in zip(job_records, normalized_rows):
            is_new = self.save_job(record, normalized)
            if is_new:
                stats["new"] += 1
            else:
                stats["skipped"] += 1
        return stats

    def get_jobs_without_detail(self, platform: str = None, limit: int = 0) -> List[Job]:
        """获取未抓取详情的职位"""
        session = self.get_session()
        try:
            query = session.query(Job).filter_by(is_detail_fetched=False, is_deleted=False)
            if platform:
                query = query.filter_by(platform=platform)
            if limit > 0:
                query = query.limit(limit)
            return query.all()
        finally:
            session.close()

    def log_crawl(self, platform: str, keyword: str, city: str, page: int,
                  job_count: int, status: str, error: str = None):
        """记录采集历史"""
        session = self.get_session()
        try:
            history = CrawlHistory(
                platform=platform,
                keyword=keyword,
                city=city,
                page=page,
                job_count=job_count,
                status=status,
                error_message=error
            )
            session.add(history)
            session.commit()
        finally:
            session.close()

    def get_stats(self, platform: str = None) -> dict:
        """获取统计数据"""
        session = self.get_session()
        try:
            query = session.query(Job).filter_by(is_deleted=False)
            if platform:
                query = query.filter_by(platform=platform)

            total = query.count()
            with_detail = query.filter_by(is_detail_fetched=True).count()
            ai_related = query.filter_by(is_ai_related=True).count()
            b2b = query.filter_by(is_b2b_or_platform=True).count()

            return {
                "total": total,
                "with_detail": with_detail,
                "ai_related": ai_related,
                "b2b": b2b,
            }
        finally:
            session.close()

    @staticmethod
    def _parse_salary(salary_text: str) -> tuple:
        """解析薪资范围，返回(最低K, 最高K)"""
        if not salary_text:
            return None, None

        # 匹配 "20-30K" 或 "2-3万"
        match = re.search(r'(\d+)-(\d+)\s*[kK万萬]', salary_text)
        if match:
            min_sal = int(match.group(1))
            max_sal = int(match.group(2))

            # 如果是万，转换为K
            if '万' in salary_text or '萬' in salary_text:
                min_sal *= 10
                max_sal *= 10

            return min_sal, max_sal

        return None, None
