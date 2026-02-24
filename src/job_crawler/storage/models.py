from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Index, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

Base = declarative_base()


class Job(Base):
    __tablename__ = 'jobs'

    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(50), nullable=False)
    platform_job_id = Column(String(200))
    job_link = Column(String(500), nullable=False, unique=True)

    # 基础信息
    title = Column(String(200))
    company_name = Column(String(200))
    city = Column(String(50))

    # 薪资
    salary = Column(String(100))
    salary_months = Column(String(10))
    salary_min = Column(Integer)
    salary_max = Column(Integer)

    # 要求
    experience_requirement = Column(String(100))
    education_requirement = Column(String(100))

    # 公司
    company_industry = Column(String(200))
    company_size = Column(String(100))

    # 正文
    responsibilities_text = Column(Text)
    requirements_text = Column(Text)

    # 分类
    is_ai_related = Column(Boolean, default=False)
    is_b2b_or_platform = Column(Boolean, default=False)
    ai_direction = Column(String(100))
    data_skill_requirement = Column(String(50))
    technical_background_requirement = Column(String(50))
    industry_experience_requirement = Column(String(100))

    # 元数据
    search_keyword = Column(String(200))
    crawled_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    is_detail_fetched = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)

    __table_args__ = (
        Index('idx_platform', 'platform'),
        Index('idx_city', 'city'),
        Index('idx_crawled_at', 'crawled_at'),
        Index('idx_is_ai', 'is_ai_related'),
    )


class CrawlHistory(Base):
    __tablename__ = 'crawl_history'

    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(50), nullable=False)
    keyword = Column(String(200))
    city = Column(String(50))
    page = Column(Integer)
    job_count = Column(Integer)
    crawled_at = Column(DateTime, default=datetime.now)
    status = Column(String(50))
    error_message = Column(Text)
