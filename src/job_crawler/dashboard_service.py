from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


DEFAULT_DATA_PATH = "data/jobs_zhilian_detail_only.csv"


@dataclass(frozen=True)
class FieldMap:
    index: str
    platform: str
    keyword: str
    title: str
    company: str
    city: str
    salary: str
    salary_months: str
    experience: str
    education: str
    industry: str
    company_size: str
    link: str
    is_b2b: str
    is_ai: str
    ai_direction: str
    data_skill: str
    tech_bg: str
    industry_exp: str
    responsibilities: str
    requirements: str
    fit_grade: str
    notes: str


FIELD_CANDIDATES = {
    "index": ["序号", "index"],
    "platform": ["平台", "platform"],
    "keyword": ["搜索关键词", "search_keyword"],
    "title": ["职位名称", "title"],
    "company": ["公司名称", "company_name"],
    "city": ["城市", "city"],
    "salary": ["薪资", "salary"],
    "salary_months": ["薪资月数", "salary_months"],
    "experience": ["经验要求", "experience_requirement"],
    "education": ["学历要求", "education_requirement"],
    "industry": ["公司行业", "company_industry"],
    "company_size": ["公司规模", "company_size"],
    "link": ["岗位链接", "job_link"],
    "is_b2b": ["是否B端/平台", "is_b2b_or_platform"],
    "is_ai": ["是否AI相关", "is_ai_related"],
    "ai_direction": ["AI方向（LLM/AIGC/Agent等）", "ai_direction"],
    "data_skill": ["是否要求数据能力（SQL/指标）", "data_skill_requirement"],
    "tech_bg": ["是否要求技术背景", "technical_background_requirement"],
    "industry_exp": ["是否要求行业经验", "industry_experience_requirement"],
    "responsibilities": ["岗位职责原文", "responsibilities_text"],
    "requirements": ["任职要求原文", "requirements_text"],
    "fit_grade": ["你的初判（A/B/C）", "candidate_fit_grade"],
    "notes": ["备注", "notes"],
}


def _resolve_field_map(df: pd.DataFrame) -> FieldMap:
    resolved: dict[str, str] = {}
    cols = set(df.columns)
    for key, candidates in FIELD_CANDIDATES.items():
        resolved[key] = next((c for c in candidates if c in cols), candidates[0])
        if resolved[key] not in cols:
            df[resolved[key]] = ""
    return FieldMap(**resolved)


def _safe_str_series(df: pd.DataFrame, col: str) -> pd.Series:
    return df[col].fillna("").astype(str)


def load_dataset(path: str | None = None) -> tuple[pd.DataFrame, FieldMap, Path]:
    csv_path = Path(path or DEFAULT_DATA_PATH)
    # fallback to the full file for first-time use
    if not csv_path.exists():
        raw = str(csv_path)
        if raw.endswith("_only.csv"):
            csv_path = Path(raw.replace("_only.csv", ".csv"))
        elif raw.endswith("_only_detail.csv"):
            csv_path = Path(raw.replace("_only_detail.csv", ".csv"))
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")
    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    field_map = _resolve_field_map(df)
    return df, field_map, csv_path


def _detail_mask(df: pd.DataFrame, fields: FieldMap) -> pd.Series:
    resp = _safe_str_series(df, fields.responsibilities).str.strip()
    req = _safe_str_series(df, fields.requirements).str.strip()
    return (resp != "") | (req != "")


def _top_counts(series: pd.Series, limit: int = 10) -> list[dict[str, Any]]:
    s = series.fillna("").astype(str).str.strip()
    s = s[s != ""]
    vc = s.value_counts().head(limit)
    return [{"label": idx, "count": int(val)} for idx, val in vc.items()]


def _keyword_insights(df: pd.DataFrame, fields: FieldMap) -> list[dict[str, Any]]:
    keyword_map = {
        "大模型": ["大模型", "llm"],
        "AIGC": ["aigc", "生成式"],
        "RAG": ["rag"],
        "Agent/智能体": ["agent", "智能体"],
        "Prompt": ["prompt"],
        "SQL": ["sql"],
        "数据分析": ["数据分析", "指标", "埋点"],
        "平台化": ["平台", "中台", "配置化", "多租户"],
        "项目推进": ["推进", "协同", "跨团队", "落地"],
    }
    corpus = (
        _safe_str_series(df, fields.title)
        + " "
        + _safe_str_series(df, fields.responsibilities)
        + " "
        + _safe_str_series(df, fields.requirements)
    ).str.lower()
    results: list[dict[str, Any]] = []
    for label, keys in keyword_map.items():
        count = int(corpus.apply(lambda x: any(k.lower() in x for k in keys)).sum())
        results.append({"label": label, "count": count})
    return sorted(results, key=lambda x: x["count"], reverse=True)


def build_summary(path: str | None = None) -> dict[str, Any]:
    df, f, csv_path = load_dataset(path)
    detail_mask = _detail_mask(df, f)
    city_series = _safe_str_series(df, f.city)
    ai_series = _safe_str_series(df, f.is_ai)
    b2b_series = _safe_str_series(df, f.is_b2b)
    data_skill_series = _safe_str_series(df, f.data_skill)
    tech_series = _safe_str_series(df, f.tech_bg)

    summary = {
        "file_path": str(csv_path),
        "total_rows": int(len(df)),
        "detail_completed_rows": int(detail_mask.sum()),
        "detail_remaining_rows": int((~detail_mask).sum()),
        "detail_completion_rate": round(float(detail_mask.mean()) if len(df) else 0.0, 4),
        "chengdu_rows": int(city_series.str.contains("成都", na=False).sum()),
        "ai_related_rows": int((ai_series == "是").sum()),
        "b2b_platform_rows": int((b2b_series == "是").sum()),
        "data_skill_rows": int(data_skill_series.isin(["基础", "明确要求"]).sum()),
        "data_skill_strict_rows": int((data_skill_series == "明确要求").sum()),
        "tech_bg_rows": int(tech_series.isin(["加分", "明确要求"]).sum()),
        "tech_bg_strict_rows": int((tech_series == "明确要求").sum()),
    }

    distributions = {
        "城市分布": _top_counts(city_series, 12),
        "经验要求分布": _top_counts(_safe_str_series(df, f.experience), 12),
        "学历要求分布": _top_counts(_safe_str_series(df, f.education), 12),
        "AI方向分布": _top_counts(_safe_str_series(df, f.ai_direction), 12),
        "岗位关键词分布": _top_counts(_safe_str_series(df, f.keyword), 12),
        "职位名称Top": _top_counts(_safe_str_series(df, f.title), 12),
        "常见能力关键词": _keyword_insights(df, f)[:12],
    }

    return {
        "summary": summary,
        "distributions": distributions,
        "columns": list(df.columns),
        "field_map": f.__dict__,
    }


def _apply_filters(
    df: pd.DataFrame,
    f: FieldMap,
    *,
    q: str = "",
    city: str = "",
    ai_only: bool = False,
    b2b_only: bool = False,
    has_detail: str = "",
) -> pd.DataFrame:
    out = df.copy()
    if q:
        qv = q.strip().lower()
        corpus = (
            _safe_str_series(out, f.title)
            + " "
            + _safe_str_series(out, f.company)
            + " "
            + _safe_str_series(out, f.keyword)
            + " "
            + _safe_str_series(out, f.responsibilities)
            + " "
            + _safe_str_series(out, f.requirements)
        ).str.lower()
        out = out[corpus.str.contains(qv, na=False, regex=False)]
    if city:
        out = out[_safe_str_series(out, f.city).str.contains(city, na=False, regex=False)]
    if ai_only:
        out = out[_safe_str_series(out, f.is_ai) == "是"]
    if b2b_only:
        out = out[_safe_str_series(out, f.is_b2b) == "是"]
    if has_detail in {"yes", "no"}:
        detail = _detail_mask(out, f)
        out = out[detail] if has_detail == "yes" else out[~detail]
    return out


def get_jobs_page(
    path: str | None = None,
    *,
    q: str = "",
    city: str = "",
    ai_only: bool = False,
    b2b_only: bool = False,
    has_detail: str = "",
    offset: int = 0,
    limit: int = 50,
) -> dict[str, Any]:
    df, f, csv_path = load_dataset(path)
    filtered = _apply_filters(
        df,
        f,
        q=q,
        city=city,
        ai_only=ai_only,
        b2b_only=b2b_only,
        has_detail=has_detail,
    )
    total = int(len(filtered))
    offset = max(0, int(offset))
    limit = min(200, max(1, int(limit)))
    page_df = filtered.iloc[offset : offset + limit].copy()
    page_df = page_df.where(pd.notna(page_df), "")

    records = page_df.to_dict(orient="records")
    return {
        "file_path": str(csv_path),
        "total": total,
        "offset": offset,
        "limit": limit,
        "records": records,
        "columns": list(df.columns),
        "field_map": f.__dict__,
    }


def get_filter_options(path: str | None = None) -> dict[str, Any]:
    df, f, _ = load_dataset(path)
    cities = sorted({v for v in _safe_str_series(df, f.city).str.strip().tolist() if v})
    keywords = sorted({v for v in _safe_str_series(df, f.keyword).str.strip().tolist() if v})
    return {
        "cities": cities[:200],
        "keywords": keywords[:100],
    }
