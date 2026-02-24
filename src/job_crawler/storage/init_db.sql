-- 创建数据库
CREATE DATABASE IF NOT EXISTS job_crawler DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE job_crawler;

-- 1. 职位表（核心表）
CREATE TABLE IF NOT EXISTS jobs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '自增ID',
    platform VARCHAR(50) NOT NULL COMMENT '平台：zhilian/boss/liepin',
    platform_job_id VARCHAR(200) COMMENT '平台的职位ID',
    job_link VARCHAR(500) NOT NULL COMMENT '岗位链接',

    -- 基础信息
    title VARCHAR(200) COMMENT '职位名称',
    company_name VARCHAR(200) COMMENT '公司名称',
    city VARCHAR(50) COMMENT '城市',

    -- 薪资相关
    salary VARCHAR(100) COMMENT '薪资原始文本',
    salary_months VARCHAR(10) COMMENT '薪资月数',
    salary_min INT COMMENT '最低薪资（K）',
    salary_max INT COMMENT '最高薪资（K）',

    -- 要求
    experience_requirement VARCHAR(100) COMMENT '经验要求',
    education_requirement VARCHAR(100) COMMENT '学历要求',

    -- 公司信息
    company_industry VARCHAR(200) COMMENT '公司行业',
    company_size VARCHAR(100) COMMENT '公司规模',

    -- 正文
    responsibilities_text TEXT COMMENT '岗位职责',
    requirements_text TEXT COMMENT '任职要求',

    -- 分类字段（normalize后）
    is_ai_related TINYINT(1) DEFAULT 0 COMMENT '是否AI相关',
    is_b2b_or_platform TINYINT(1) DEFAULT 0 COMMENT '是否B端/平台',
    ai_direction VARCHAR(100) COMMENT 'AI方向',
    data_skill_requirement VARCHAR(50) COMMENT '数据能力要求',
    technical_background_requirement VARCHAR(50) COMMENT '技术背景要求',
    industry_experience_requirement VARCHAR(100) COMMENT '行业经验要求',

    -- 元数据
    search_keyword VARCHAR(200) COMMENT '搜索关键词',
    crawled_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '采集时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_detail_fetched TINYINT(1) DEFAULT 0 COMMENT '是否已抓取详情',
    is_deleted TINYINT(1) DEFAULT 0 COMMENT '软删除标记',

    -- 唯一索引（防止重复）
    UNIQUE KEY uk_job_link (job_link),

    -- 查询索引
    KEY idx_platform (platform),
    KEY idx_city (city),
    KEY idx_crawled_at (crawled_at),
    KEY idx_is_ai (is_ai_related),
    KEY idx_salary (salary_min, salary_max)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='职位表';

-- 2. 采集历史表
CREATE TABLE IF NOT EXISTS crawl_history (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    platform VARCHAR(50) NOT NULL COMMENT '平台',
    keyword VARCHAR(200) COMMENT '关键词',
    city VARCHAR(50) COMMENT '城市',
    page INT COMMENT '页码',
    job_count INT COMMENT '采集职位数',
    crawled_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '采集时间',
    status VARCHAR(50) COMMENT '状态：success/blocked/error',
    error_message TEXT COMMENT '错误信息',

    KEY idx_platform_time (platform, crawled_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采集历史';

-- 3. 平台账号表（多账号管理）
CREATE TABLE IF NOT EXISTS platform_accounts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    platform VARCHAR(50) NOT NULL COMMENT '平台',
    account_name VARCHAR(100) COMMENT '账号名称',
    session_dir VARCHAR(500) COMMENT 'Cookie存储目录',
    daily_quota INT DEFAULT 50 COMMENT '每日配额',
    used_today INT DEFAULT 0 COMMENT '今日已用',
    last_used_at DATETIME COMMENT '最后使用时间',
    is_blocked TINYINT(1) DEFAULT 0 COMMENT '是否被限制',
    blocked_until DATETIME COMMENT '限制到何时',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    UNIQUE KEY uk_platform_name (platform, account_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='平台账号';

-- 4. 每日统计表
CREATE TABLE IF NOT EXISTS daily_stats (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    stat_date DATE NOT NULL COMMENT '统计日期',
    platform VARCHAR(50) COMMENT '平台',
    total_jobs INT DEFAULT 0 COMMENT '总职位数',
    new_jobs INT DEFAULT 0 COMMENT '新增职位数',
    detail_fetched INT DEFAULT 0 COMMENT '详情抓取数',
    blocked_count INT DEFAULT 0 COMMENT '被限制次数',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    UNIQUE KEY uk_date_platform (stat_date, platform)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='每日统计';
