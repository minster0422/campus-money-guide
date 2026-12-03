from __future__ import annotations

import base64
import json
from datetime import datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import cv2
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from services.calculator import (
    calculate_goal_plan,
    calculate_hourly_income,
    calculate_savings_projection,
    compare_goal_scenarios,
    format_money,
)
from services.finance_page import render_finance
from services.card_price import fetch_card_price, saved_price
from services.card_vision import CardMatcher
from services.market import build_reference_history, market_snapshot_summary
from services.recommendation import filter_opportunities, rank_opportunities, recommend_savings


ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
KST = ZoneInfo("Asia/Seoul")


def image_data_uri(path: Path, mime_type: str) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


NAV_ITEMS = ["홈", "경제기회", "목표계획", "체크카드", "대체자산", "관심목록"]
NAV_LABELS = {
    "홈": "홈",
    "경제기회": "자꾸찾아",
    "목표계획": "자꾸모아",
    "체크카드": "자꾸아껴",
    "대체자산": "자꾸봐",
    "관심목록": "자꾸담아",
}

st.set_page_config(
    page_title="자꾸 | 대학생 맞춤 자산 다이어리",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    :root {
        --ink: #191f28;
        --sub: #6b7684;
        --blue: #2f7a32;
        --blue-soft: #eff8e9;
        --surface: #f2f4f6;
        --line: #e5e8eb;
        --green: #00a77b;
        --red: #f04452;
    }
    .stApp { background: #ffffff; color: var(--ink); }
    .block-container, [data-testid="stAppViewBlockContainer"] {
        max-width: 1120px; padding: 1rem 1.5rem 4.5rem;
    }
    [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
    [data-testid="stStatusWidget"], #MainMenu, footer { display: none !important; }
    .stAppViewContainer > .main { padding-top: 0 !important; }
    h1 a, h2 a, h3 a, [data-testid="stHeaderActionElements"] { display: none !important; }
    h1, h2, h3 { color: var(--ink); letter-spacing: -.035em; }
    h1 { font-size: 2.35rem !important; line-height: 1.2 !important; }
    h2 { font-size: 1.55rem !important; }
    h3 { font-size: 1.08rem !important; }
    p { color: var(--ink); }
    .nav-brand { display: flex; align-items: center; gap: .65rem; min-height: 44px; }
    .nav-brand-mark {
        width: 38px; height: 38px; border-radius: 13px; display: grid; place-items: center;
        background: var(--blue); color: #fff; font-size: .92rem; font-weight: 900;
        box-shadow: 0 7px 18px rgba(47,122,50,.16);
    }
    .nav-brand-copy strong { display: block; font-size: 1.05rem; letter-spacing: -.035em; }
    .nav-brand-copy span { display: block; color: var(--sub); font-size: .72rem; margin-top: .05rem; }
    div[role="radiogroup"] { gap: .1rem; justify-content: flex-end; }
    div[role="radiogroup"] label {
        background: transparent; padding: .48rem .62rem; border-radius: 10px;
        transition: background .15s ease;
    }
    div[role="radiogroup"] label:hover { background: var(--surface); }
    div[role="radiogroup"] label:has(input:checked) { background: var(--ink); color: #fff; }
    div[role="radiogroup"] label:has(input:checked) p { color: #fff !important; }
    div[role="radiogroup"] [data-testid="stMarkdownContainer"] p { font-size: .9rem; font-weight: 700; }
    [data-testid="stRadioOption"] > div > div:first-child { display: none !important; }
    .top-divider { height: 1px; background: var(--line); margin: .55rem 0 1.25rem; }
    .brand-hero {
        display: grid; grid-template-columns: 1.2fr .8fr; overflow: hidden;
        min-height: 350px; margin: 0 0 1.25rem; border-radius: 30px;
        background: linear-gradient(135deg, #eef8dc 0%, #f8fbef 58%, #f3f9e6 100%);
        box-shadow: inset 0 0 0 1px rgba(84,126,48,.08);
    }
    .brand-hero-copy { position: relative; z-index: 1; align-self: center; padding: 2.4rem 0 2.4rem 2.6rem; }
    .brand-hero-copy .eyebrow { color: #397c2f; }
    .brand-hero h1 {
        color: #173b22; font-size: 2.55rem !important; line-height: 1.18 !important;
        letter-spacing: -.052em; margin: .65rem 0 .8rem;
    }
    .brand-hero p { color: #58705d; font-size: 1rem; line-height: 1.62; max-width: 570px; margin: 0; }
    .hero-flow { display: flex; flex-wrap: wrap; gap: .45rem; margin-top: 1.25rem; }
    .hero-flow span {
        display: inline-flex; align-items: center; min-height: 34px; padding: .35rem .7rem;
        border-radius: 999px; background: rgba(255,255,255,.72); color: #35633a;
        border: 1px solid rgba(73,119,51,.12); font-size: .76rem; font-weight: 800;
    }
    .brand-hero-art { min-width: 0; min-height: 350px; }
    .brand-hero-art img {
        display: block; width: 100%; height: 100%; object-fit: cover; object-position: center;
        mix-blend-mode: multiply;
        -webkit-mask-image: linear-gradient(to right, transparent 0%, #000 20%, #000 100%);
        mask-image: linear-gradient(to right, transparent 0%, #000 20%, #000 100%);
    }
    .kku-story-intro { margin: .15rem 0 1rem; }
    .kku-story-intro h3 { margin: 0 0 .3rem; }
    .kku-story-intro p { color: var(--sub); font-size: .88rem; line-height: 1.55; margin: 0; }
    .kku-level-grid { display: grid; grid-template-columns: repeat(5,minmax(0,1fr)); gap: .65rem; }
    .kku-level-card {
        overflow: hidden; border-radius: 18px; padding: .38rem .38rem .7rem;
        background: linear-gradient(155deg, #ffffff 0%, #f6faef 100%);
        border: 1px solid #dce9cd; box-shadow: 0 10px 24px rgba(38,72,30,.08);
    }
    .kku-level-card img { display: block; width: 100%; aspect-ratio: 1; object-fit: cover; border-radius: 14px; }
    .kku-level-card b { display: block; color: #263d20; font-size: .8rem; text-align: center; margin-top: .5rem; }
    .kku-level-card span { display: block; color: #71806c; font-size: .68rem; text-align: center; margin-top: .15rem; }
    .kku-profile-poster {
        display: block; width: min(100%, 720px); margin: .35rem auto 0; border-radius: 22px;
        box-shadow: 0 15px 40px rgba(38,72,30,.12); border: 1px solid #dce9cd;
    }
    .hero { max-width: 980px; margin: .2rem 0 .85rem; }
    .hero h1 { font-size: 2.45rem; line-height: 1.18; margin: .55rem 0 .72rem; letter-spacing: -.045em; }
    .hero h1 span { color: var(--ink); }
    .eyebrow { color: var(--blue); font-size: .78rem; font-weight: 800; letter-spacing: .08em; }
    .lead { color: var(--sub); font-size: 1rem; line-height: 1.58; max-width: 920px; margin: 0; }
    .demo-note {
        display: inline-flex; align-items: center; gap: .45rem; color: var(--sub);
        background: var(--surface); border-radius: 999px; padding: .42rem .72rem;
        font-size: .76rem; margin: .3rem 0 1.1rem;
    }
    .home-summary {
        background: linear-gradient(135deg, #f2f9e8 0%, #f8fbf3 55%, #f3fbf8 100%);
        border-radius: 26px; padding: 1.85rem 2rem; margin: 1.5rem 0 1.7rem;
    }
    .home-summary h2 { font-size: 1.65rem !important; margin: .35rem 0 1.4rem; }
    .summary-grid { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: .7rem; }
    .summary-stat { background: rgba(255,255,255,.82); border-radius: 16px; padding: 1rem; }
    .summary-stat span { color: var(--sub); font-size: .76rem; display: block; margin-bottom: .3rem; }
    .summary-stat b { font-size: 1.18rem; letter-spacing: -.03em; }
    .quick-plan {
        background: linear-gradient(135deg, #245c2a 0%, #2f7a32 58%, #62a33d 100%);
        color: #fff; border-radius: 26px; padding: 1.8rem 2rem 1.6rem; margin: .2rem 0 .65rem;
    }
    .quick-plan .eyebrow { color: #e7f4dc; }
    .quick-plan h2 { color: #fff; font-size: 1.75rem !important; line-height: 1.35; margin: .45rem 0 1.25rem; }
    .quick-plan-grid { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: .65rem; }
    .quick-plan-step { background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.18); border-radius: 16px; padding: 1rem; }
    .quick-plan-step span { color: #e7f4dc; display: block; font-size: .74rem; margin-bottom: .35rem; }
    .quick-plan-step b { color: #fff; display: block; font-size: 1.12rem; letter-spacing: -.03em; }
    .quick-plan-note { color: #edf8e5; font-size: .76rem; line-height: 1.5; margin-top: .9rem; }
    .section-head { margin-top: 2.65rem; margin-bottom: .8rem; }
    .section-head h2 { margin: .25rem 0 .2rem; }
    .section-head p { color: var(--sub); margin: 0; font-size: .9rem; }
    .op-row { padding: 1.1rem .15rem; }
    .op-tags { display: flex; flex-wrap: wrap; gap: .35rem; margin-bottom: .55rem; }
    .pill {
        display: inline-block; padding: .28rem .55rem; border-radius: 999px;
        background: var(--surface); color: var(--sub); font-size: .72rem; font-weight: 700;
    }
    .pill.blue { background: var(--blue-soft); color: var(--blue); }
    .pill.green { background: #e8f8f3; color: #008f69; }
    .pill.amber { background: #fff3df; color: #b85c00; }
    .pill.red { background: #ffebee; color: var(--red); }
    .op-title { font-size: 1.06rem; font-weight: 800; letter-spacing: -.025em; margin-bottom: .35rem; }
    .op-meta { color: var(--sub); font-size: .82rem; line-height: 1.55; }
    .op-money { font-size: .88rem; font-weight: 800; color: var(--ink); margin-top: .45rem; }
    .row-divider { height: 1px; background: var(--line); }
    .soft-card { background: var(--surface); border-radius: 20px; padding: 1.4rem; min-height: 100%; }
    .soft-card .label { color: var(--sub); font-size: .78rem; }
    .soft-card .big { font-size: 1.45rem; font-weight: 800; letter-spacing: -.04em; margin: .35rem 0; }
    .soft-card .desc { color: var(--sub); font-size: .82rem; line-height: 1.5; }
    .progress-track { height: 10px; background: #dfe4ea; border-radius: 999px; overflow: hidden; margin: .9rem 0 .45rem; }
    .progress-fill { height: 100%; background: var(--blue); border-radius: inherit; }
    .progress-meta { display: flex; justify-content: space-between; color: var(--sub); font-size: .75rem; }
    .detail-hero { padding: .5rem 0 1rem; }
    .detail-hero h1 { margin: .55rem 0 .4rem; }
    .detail-amount { font-size: 1.35rem; font-weight: 800; margin-top: 1.05rem; }
    .fact-list { display: grid; gap: 0; }
    .fact-row { display: flex; justify-content: space-between; gap: 1rem; padding: .9rem 0; border-bottom: 1px solid var(--line); }
    .fact-row:last-child { border-bottom: 0; }
    .fact-row span { color: var(--sub); font-size: .85rem; }
    .fact-row b { font-size: .86rem; text-align: right; }
    .reason-box { background: var(--blue-soft); border-radius: 18px; padding: 1.1rem; }
    .reason-box b { display: block; color: var(--blue); margin-bottom: .4rem; }
    .reason-box p { margin: 0; font-size: .86rem; line-height: 1.55; }
    .goal-total { font-size: 2.1rem; font-weight: 800; letter-spacing: -.05em; }
    .goal-sub { color: var(--sub); font-size: .85rem; }
    .impact-card { background: #eef8f5; border-radius: 18px; padding: 1.05rem; margin-top: .8rem; }
    .impact-card b { font-size: 1.05rem; }
    .impact-card p { color: var(--sub); font-size: .82rem; margin: .35rem 0 0; }
    .scenario-grid { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: .7rem; margin: 1rem 0 .75rem; }
    .scenario-card { border: 1px solid var(--line); border-radius: 18px; padding: 1.1rem; background: #fff; }
    .scenario-card.active { border-color: #b9d7a5; background: var(--blue-soft); }
    .scenario-card .label { color: var(--sub); font-size: .78rem; }
    .scenario-card .amount { font-size: 1.38rem; font-weight: 800; letter-spacing: -.04em; margin: .32rem 0; }
    .scenario-card .desc { color: var(--sub); font-size: .78rem; line-height: 1.5; }
    .scenario-impact { color: #2f7a32; font-size: .9rem; font-weight: 800; margin: .35rem 0 1rem; }
    .path-grid { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: .65rem; margin-top: 1rem; }
    .path-step { background: #fff; border: 1px solid var(--line); border-radius: 16px; padding: 1rem; }
    .path-step span { color: var(--sub); display: block; font-size: .74rem; margin-bottom: .35rem; }
    .path-step b { display: block; font-size: 1rem; letter-spacing: -.025em; }
    .path-step small { color: var(--sub); display: block; font-size: .7rem; line-height: 1.45; margin-top: .35rem; }
    .market-number { font-size: 2rem; font-weight: 800; letter-spacing: -.045em; }
    .positive { color: var(--green) !important; font-weight: 800; }
    .negative { color: var(--red) !important; font-weight: 800; }
    .asset-row { padding: .8rem 0; }
    .asset-name { font-size: 1rem; font-weight: 800; }
    .asset-meta { color: var(--sub); font-size: .78rem; margin-top: .3rem; }
    .asset-price { font-size: .95rem; font-weight: 800; text-align: right; }
    .asset-delta { font-size: .76rem; text-align: right; margin-top: .25rem; }
    .asset-thumb {
        width: 76px; height: 106px; border-radius: 10px; overflow: hidden;
        display: grid; place-items: center; background: var(--surface); margin: .45rem auto;
    }
    .asset-thumb img { width: 100%; height: 100%; object-fit: contain; }
    .asset-thumb-placeholder { color: var(--sub); font-size: 1.5rem; }
    .asset-card-image {
        max-width: 260px; margin: .4rem auto 1rem; padding: .8rem;
        border-radius: 22px; background: linear-gradient(145deg, #f8fbf3, #eff8e9);
        box-shadow: 0 14px 36px rgba(25,31,40,.10);
    }
    .asset-card-image img { width: 100%; display: block; border-radius: 14px; }
    .tcg-card-kicker { color: var(--blue); font-size: .75rem; font-weight: 800; letter-spacing: .06em; margin-top: .15rem; }
    .tcg-card-name { font-size: 1rem; font-weight: 800; letter-spacing: -.025em; line-height: 1.35; margin: .28rem 0 .15rem; }
    .tcg-card-price { font-size: 1.12rem; font-weight: 800; letter-spacing: -.03em; }
    .tcg-card-meta { color: var(--sub); font-size: .75rem; line-height: 1.45; margin: .15rem 0 .55rem; }
    .warning-box { background: #fff7e8; color: #8b5e00; border-radius: 16px; padding: .9rem 1rem; font-size: .82rem; line-height: 1.5; }
    .empty-state { text-align: center; padding: 3rem 1rem; color: var(--sub); background: var(--surface); border-radius: 22px; }
    .footer-note { color: var(--sub); font-size: .76rem; margin-top: 3rem; text-align: center; }
    .stButton > button, .stLinkButton > a {
        border: 0 !important; border-radius: 12px !important; min-height: 42px;
        font-weight: 800 !important; box-shadow: none !important;
    }
    .stButton > button { background: var(--surface); color: var(--ink); }
    .stButton > button:hover { background: #e8ebee; color: var(--ink); }
    .stButton > button[kind="primary"] { background: var(--blue); color: #fff; }
    .stButton > button[kind="primary"]:hover { background: #1b64da; color: #fff; }
    .stLinkButton > a { background: var(--surface) !important; color: var(--ink) !important; }
    [data-testid="stExpander"] { border: 0 !important; border-radius: 16px !important; background: var(--surface); }
    [data-testid="stExpander"] summary { min-height: 48px; }
    [data-testid="stNumberInput"], [data-baseweb="select"] { border-radius: 12px; }
    [data-testid="stVegaLiteChart"] { margin-top: -.4rem; }
    @media (max-width: 760px) {
        .block-container, [data-testid="stAppViewBlockContainer"] { padding: .75rem 1rem 3.5rem; }
        h1 { font-size: 1.85rem !important; }
        .nav-brand-copy span { display: none; }
        .top-divider { margin: .55rem 0 1rem; }
        .brand-hero { grid-template-columns: 1fr; border-radius: 22px; min-height: 0; }
        .brand-hero-copy { padding: 1.5rem 1.35rem 1.25rem; }
        .brand-hero h1 { font-size: 2rem !important; line-height: 1.2 !important; margin: .5rem 0 .7rem; }
        .brand-hero p { font-size: .92rem; line-height: 1.58; }
        .hero-flow { gap: .35rem; margin-top: .95rem; }
        .hero-flow span { min-height: 31px; padding: .3rem .58rem; font-size: .7rem; }
        .brand-hero-art { min-height: 235px; max-height: 235px; }
        .brand-hero-art img {
            -webkit-mask-image: linear-gradient(to bottom, transparent 0%, #000 16%, #000 100%);
            mask-image: linear-gradient(to bottom, transparent 0%, #000 16%, #000 100%);
            object-position: center 36%;
        }
        .kku-level-grid { grid-template-columns: repeat(2,minmax(0,1fr)); }
        .kku-level-card:last-child { grid-column: 1 / -1; width: calc(50% - .33rem); justify-self: center; }
        .hero { margin-bottom: .8rem; }
        .hero h1 { font-size: 2rem; line-height: 1.22; margin: .5rem 0 .68rem; }
        .lead { font-size: .94rem; line-height: 1.6; }
        .summary-grid { grid-template-columns: 1fr; }
        .quick-plan { padding: 1.3rem; border-radius: 20px; }
        .quick-plan h2 { font-size: 1.35rem !important; }
        .quick-plan-grid { grid-template-columns: 1fr; }
        .path-grid { grid-template-columns: 1fr 1fr; }
        .scenario-grid { grid-template-columns: 1fr; }
        .home-summary { padding: 1.3rem; border-radius: 20px; margin-top: 1.2rem; }
        .home-summary h2 { font-size: 1.35rem !important; margin-bottom: 1rem; }
        .section-head { margin-top: 2.1rem; }
        .op-row { padding: .9rem 0 .65rem; }
        div[role="radiogroup"] { justify-content: flex-start; overflow-x: auto; flex-wrap: nowrap; }
        div[role="radiogroup"] label { white-space: nowrap; padding: .45rem .58rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=60)
def load_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    opportunities = pd.read_csv(DATA_DIR / "opportunities.csv")
    savings = pd.read_csv(DATA_DIR / "savings.csv")
    alternatives = pd.read_csv(DATA_DIR / "alternative_assets.csv")
    opportunities["deadline"] = pd.to_datetime(opportunities["deadline"], errors="coerce")
    return opportunities, savings, alternatives


@st.cache_data(ttl=300)
def load_scan_cards() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "card_scan_cards.csv")


@st.cache_resource
def load_card_matcher(card_ids: tuple[str, ...]) -> CardMatcher:
    cards = load_scan_cards().set_index("id")
    matcher = CardMatcher()
    for card_id in card_ids:
        matcher.add(card_id, cv2.imread(str(ROOT / cards.loc[card_id, "image_path"]), cv2.IMREAD_COLOR))
    return matcher


@st.cache_data(ttl=3600, show_spinner=False)
def live_card_price(lang: str, card_id: str):
    return fetch_card_price(lang, card_id)


@st.cache_data(ttl=60)
def load_opportunity_meta() -> dict[str, object]:
    path = DATA_DIR / "opportunities_meta.json"
    if not path.exists():
        return {"source_type": "demo", "count": 0}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"source_type": "demo", "count": 0}


def opportunity_data_note() -> str:
    meta = load_opportunity_meta()
    if meta.get("source_type") == "official_school_notices":
        fetched_at = str(meta.get("fetched_at", "")).replace("T", " ")[:16]
        return (
            f"● {meta.get('school', '학교')} 공식 공고 {int(meta.get('count', 0))}건"
            f" · 마지막 수집 {fetched_at}"
        )
    return "● 교내 공고는 화면 검증용 데모 데이터입니다"


def init_state(opportunities: pd.DataFrame, alternatives: pd.DataFrame) -> None:
    defaults = {
        "main_nav": "홈",
        "favorites": set(),
        "favorite_assets": set(),
        "goal_opportunities": set(),
        "selected_opportunity": str(opportunities.iloc[0]["id"]),
        "opportunity_detail": False,
        "selected_asset": str(alternatives.iloc[0]["id"]),
        "asset_detail": False,
        "profile_grade": 1,
        "profile_residence": "전체",
        "profile_region": "",
        "profile_hours": 6,
        "profile_interests": [],
        "target_amount": 1_500_000,
        "current_amount": 300_000,
        "owned_asset_amount": 0,
        "remaining_months": 6,
        "work_hours_per_week": 6,
        "work_months": 2,
        "asset_period": "6개월",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def clean_title(value: object) -> str:
    return str(value).replace("[데모] ", "").strip()


def format_asset_value(value: object, currency: object) -> str:
    amount = float(value)
    unit = str(currency)
    if unit == "USD":
        return f"${amount:,.0f}"
    if unit == "EUR":
        return f"€{amount:,.2f}"
    if unit == "INDEX":
        return f"{amount:,.1f} pt"
    return format_money(amount)


def asset_change_text(asset: pd.Series) -> str:
    if pd.isna(asset.get("change_percent")):
        return "변동률 미제공"
    return f"{asset['change_period']} {float(asset['change_percent']):+.1f}%"


def asset_reference_history(asset: pd.Series) -> pd.DataFrame:
    return build_reference_history(
        asset["current_value"],
        asset.get("change_percent"),
        as_of=str(asset["as_of"]),
        period_days=int(asset.get("change_days", 0) or 0),
    )


def asset_image_path(asset: pd.Series) -> Path | None:
    value = asset.get("image_path")
    if not isinstance(value, str) or not value.strip():
        return None
    path = ROOT / value
    return path if path.exists() else None


def opportunity_amount(row: pd.Series) -> str:
    amount_note = row.get("amount_note", "")
    if isinstance(amount_note, str) and amount_note.strip():
        return amount_note.strip()
    minimum = int(row.get("amount_min", 0) or 0)
    maximum = int(row.get("amount_max", 0) or 0)
    if minimum <= 0 and maximum <= 0:
        return "원문에서 확인"
    if minimum == maximum:
        return format_money(minimum)
    return f"{format_money(minimum)} ~ {format_money(maximum)}"


def deadline_label(value: object) -> str:
    if pd.isna(value):
        return "마감일 원문 확인"
    deadline = pd.Timestamp(value).date()
    days = (deadline - datetime.now(KST).date()).days
    if days == 0:
        return "오늘 마감"
    if days > 0:
        return f"D-{days}"
    return f"마감됨 · {abs(days)}일 전"


def region_requirement_label(row: pd.Series) -> str:
    value = row.get("region_requirement", "제한 없음")
    if pd.isna(value) or not str(value).strip():
        return "제한 없음"
    return str(value).replace("|", "·")


def category_icon(category: str) -> str:
    return {
        "레고": "🧱",
        "TCG": "🃏",
        "시계": "⌚",
        "스니커즈": "👟",
        "와인": "🍷",
    }.get(category, "◇")


def go_to(page: str) -> None:
    st.session_state.main_nav = page
    if page == "경제기회":
        st.session_state.opportunity_detail = False
    if page == "대체자산":
        st.session_state.asset_detail = False


def handle_navigation() -> None:
    if st.session_state.main_nav == "경제기회":
        st.session_state.opportunity_detail = False
    if st.session_state.main_nav == "대체자산":
        st.session_state.asset_detail = False


def open_opportunity(opportunity_id: str) -> None:
    st.session_state.selected_opportunity = opportunity_id
    st.session_state.opportunity_detail = True
    st.session_state.main_nav = "경제기회"
    st.session_state.opportunity_scroll_top = True
    st.session_state.opportunity_scroll_nonce = (
        int(st.session_state.get("opportunity_scroll_nonce", 0)) + 1
    )


def close_opportunity() -> None:
    st.session_state.opportunity_detail = False


def toggle_opportunity(opportunity_id: str) -> None:
    favorites = st.session_state.favorites
    if opportunity_id in favorites:
        favorites.remove(opportunity_id)
    else:
        favorites.add(opportunity_id)


def add_to_goal(opportunity_id: str) -> None:
    st.session_state.goal_opportunities.add(opportunity_id)
    st.session_state[f"goal-check-{opportunity_id}"] = True
    st.session_state.goal_added_id = opportunity_id
    st.session_state.main_nav = "목표계획"


def start_quick_plan(opportunity_id: str, work_hours: int) -> None:
    st.session_state.work_hours_per_week = max(int(work_hours), 1)
    add_to_goal(opportunity_id)


def open_asset(asset_id: str) -> None:
    st.session_state.selected_asset = asset_id
    st.session_state.asset_detail = True
    st.session_state.main_nav = "대체자산"


def close_asset() -> None:
    st.session_state.asset_detail = False


def toggle_asset(asset_id: str) -> None:
    favorites = st.session_state.favorite_assets
    if asset_id in favorites:
        favorites.remove(asset_id)
    else:
        favorites.add(asset_id)


def sync_goal_check(opportunity_id: str, key: str) -> None:
    if st.session_state[key]:
        st.session_state.goal_opportunities.add(opportunity_id)
    else:
        st.session_state.goal_opportunities.discard(opportunity_id)


def render_section_head(kicker: str, title: str, description: str = "") -> None:
    desc = f"<p>{escape(description)}</p>" if description else ""
    st.markdown(
        f'<div class="section-head"><div class="eyebrow">{escape(kicker)}</div>'
        f'<h2>{escape(title)}</h2>{desc}</div>',
        unsafe_allow_html=True,
    )


def render_price_chart(history: pd.DataFrame, *, height: int = 260, compact: bool = False) -> None:
    color = "#00a77b" if history.iloc[-1]["price"] >= history.iloc[0]["price"] else "#f04452"
    chart = {
        "height": height,
        "layer": [
            {
                "mark": {"type": "area", "line": False, "color": color, "opacity": 0.08},
                "encoding": {
                    "x": {"field": "date", "type": "temporal", "axis": None if compact else {"title": None, "format": "%m월", "labelColor": "#8b95a1", "grid": False}},
                    "y": {"field": "price", "type": "quantitative", "axis": None if compact else {"title": None, "labelColor": "#8b95a1", "gridColor": "#f2f4f6", "format": ",.0f", "tickCount": 4}, "scale": {"zero": False}},
                },
            },
            {
                "mark": {"type": "line", "color": color, "strokeWidth": 2.5},
                "encoding": {
                    "x": {"field": "date", "type": "temporal", "axis": None},
                    "y": {"field": "price", "type": "quantitative", "axis": None, "scale": {"zero": False}},
                    "tooltip": [
                        {"field": "date", "type": "temporal", "title": "기준일", "format": "%Y-%m-%d"},
                        {"field": "price", "type": "quantitative", "title": "가격", "format": ",.0f"},
                    ],
                },
            },
        ],
        "config": {"view": {"stroke": None}},
    }
    st.vega_lite_chart(history, chart, width="stretch")


def render_opportunity_row(row: pd.Series, *, prefix: str, show_actions: bool = True) -> None:
    opportunity_id = str(row["id"])
    title = escape(clean_title(row["title"]))
    amount = escape(opportunity_amount(row))
    reason = escape(str(row.get("match_reason", row["summary"])))
    region_label = region_requirement_label(row)
    region_pill = (
        f'<span class="pill amber">{escape(region_label)} 지역 조건</span>'
        if region_label != "제한 없음"
        else ""
    )
    is_closed = bool(row.get("is_closed", False))
    deadline_pill_class = "pill red" if is_closed else "pill"
    match_pill = (
        ""
        if is_closed
        else f'<span class="pill green">{int(row.get("match_score", 0))}% 일치</span>'
    )
    left, right = st.columns([4.2, 1.15], vertical_alignment="center")
    with left:
        st.markdown(
            f"""
            <div class="op-row">
              <div class="op-tags">
                <span class="pill blue">{escape(str(row['category']))}</span>
                <span class="{deadline_pill_class}">{escape(deadline_label(row['deadline']))}</span>
                {match_pill}
                {region_pill}
              </div>
              <div class="op-title">{title}</div>
              <div class="op-meta">{escape(str(row['organization']))} · {reason}</div>
              <div class="op-money">{escape(str(row['benefit_type']))} · {amount}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    if show_actions:
        with right:
            st.button(
                "자세히 보기",
                key=f"{prefix}-open-{opportunity_id}",
                width="stretch",
                on_click=open_opportunity,
                args=(opportunity_id,),
            )
            favorite = opportunity_id in st.session_state.favorites
            st.button(
                "저장됨 ✓" if favorite else "관심 저장",
                key=f"{prefix}-fav-{opportunity_id}",
                width="stretch",
                on_click=toggle_opportunity,
                args=(opportunity_id,),
            )
    st.markdown('<div class="row-divider"></div>', unsafe_allow_html=True)


def render_header() -> str:
    brand, navigation = st.columns([.42, 1.58], vertical_alignment="center")
    with brand:
        st.markdown(
            '<div class="nav-brand"><div class="nav-brand-mark">꾸</div>'
            '<div class="nav-brand-copy"><strong>자꾸</strong><span>대학생 맞춤 자산 다이어리</span></div></div>',
            unsafe_allow_html=True,
        )
    with navigation:
        page = st.radio(
            "주요 화면",
            NAV_ITEMS,
            horizontal=True,
            label_visibility="collapsed",
            key="main_nav",
            on_change=handle_navigation,
            format_func=lambda item: NAV_LABELS[item],
        )
    st.markdown('<div class="top-divider"></div>', unsafe_allow_html=True)
    return page


def render_profile_controls(opportunities: pd.DataFrame) -> None:
    with st.expander("내 조건 수정 · 추천 기준 보기"):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.selectbox("학년", [1, 2, 3, 4], key="profile_grade")
        with c2:
            st.selectbox("거주 형태", ["전체", "기숙사", "자취"], key="profile_residence")
        with c3:
            st.slider("주당 활동 가능 시간", 0, 20, key="profile_hours")
        with c4:
            st.text_input(
                "거주·연고 지역",
                key="profile_region",
                placeholder="예: 통영시, 아산시",
            )
        categories = sorted(opportunities["category"].unique().tolist())
        st.multiselect("관심 있는 기회", categories, key="profile_interests")
        st.caption(
            "지역을 비워두면 특정 시·군·구 거주 또는 출신 조건이 있는 공고는 추천 가능 목록에서 제외됩니다. "
            "입력한 조건은 별도로 저장하지 않습니다."
        )


def render_kku_story() -> None:
    story_dir = ROOT / "assets" / "kku_story"
    levels = [
        ("첫싹꾸", "처음이라 서툴지만 시작했어요", story_dir / "kku-level-1-unified.jpg", "image/jpeg"),
        ("모아꾸", "작은 돈을 꾸준히 모아요", story_dir / "kku-level-2-unified.jpg", "image/jpeg"),
        ("배우꾸", "금융과 자산을 배워가요", story_dir / "kku-level-3-unified.jpg", "image/jpeg"),
        ("이루꾸", "목표를 이루며 자신감을 얻어요", story_dir / "kku-level-4-unified.jpg", "image/jpeg"),
        ("빛나꾸", "나만의 계획으로 새 목표에 도전해요", story_dir / "kku-level-5-unified.jpg", "image/jpeg"),
    ]
    with st.expander("🌱 꾸의 성장 이야기 · 캐릭터 소개"):
        growth_tab, profile_tab = st.tabs(["성장 단계", "꾸 프로필"])
        with growth_tab:
            st.markdown(
                '<div class="kku-story-intro"><h3>조금씩 모으고 배우며 성장하는 꾸</h3>'
                '<p>자꾸에서 기회를 찾고 목표를 채워가는 과정을 다섯 단계로 표현했습니다.</p></div>',
                unsafe_allow_html=True,
            )
            cards = []
            for name, description, path, mime_type in levels:
                uri = image_data_uri(path, mime_type)
                cards.append(
                    f'<div class="kku-level-card"><img src="{uri}" alt="{name}">'
                    f'<b>{name}</b><span>{description}</span></div>'
                )
            st.markdown(f'<div class="kku-level-grid">{"".join(cards)}</div>', unsafe_allow_html=True)
        with profile_tab:
            profile_uri = image_data_uri(story_dir / "kku-profile.jpg", "image/jpeg")
            st.markdown(
                '<div class="kku-story-intro"><h3>자꾸자꾸 성장하는 초록 친구, 꾸</h3>'
                '<p>대학생의 첫 금융 습관과 목표 달성을 함께하는 자꾸의 마스코트입니다.</p></div>'
                f'<img class="kku-profile-poster" src="{profile_uri}" alt="꾸 캐릭터 프로필">',
                unsafe_allow_html=True,
            )


def render_home(ranked: pd.DataFrame, alternatives: pd.DataFrame) -> None:
    eligible = ranked[ranked["eligible"]]
    noncompetitive = eligible[eligible["competition"] != "경쟁형"]
    mascot_uri = image_data_uri(ROOT / "assets" / "jakku-hero-mascot.jpg", "image/jpeg")
    st.markdown(
        f'<div class="brand-hero"><div class="brand-hero-copy">'
        '<div class="eyebrow">대학생 맞춤 자산 다이어리</div>'
        '<h1>작은 기회도 자꾸 모으면,<br>내 자산이 되니까</h1>'
        '<p>내 조건에 맞는 장학·근로·공모전을 찾고, 가진 돈과 목표를 입력하면 앞으로 필요한 저축 계획이 바로 달라집니다.</p>'
        '<div class="hero-flow"><span>기회를 찾고</span><span>목표를 세우고</span><span>시세를 확인해요</span></div>'
        f'</div><div class="brand-hero-art"><img src="{mascot_uri}" alt="자꾸 캐릭터 꾸"></div></div>',
        unsafe_allow_html=True,
    )
    quick_candidates = noncompetitive[
        (noncompetitive["amount_max"] > 0)
        | noncompetitive["amount_note"].fillna("").str.contains("시급")
    ]
    if not quick_candidates.empty:
        quick = quick_candidates.iloc[0].copy()
        quick_id = str(quick["id"])
        preview_hours = max(int(st.session_state.profile_hours), 1)
        hourly = calculate_hourly_income(
            quick["amount_note"],
            weekly_hours=preview_hours,
            months=int(st.session_state.work_months),
        )
        if hourly is not None:
            quick["amount_min"] = hourly.income_min
            quick["amount_max"] = hourly.income_max
            income_text = f"약 {format_money(hourly.income_min)}–{format_money(hourly.income_max)}"
            assumption = f"주 {preview_hours}시간 · {hourly.months}개월 근로 가정"
        else:
            income_text = opportunity_amount(quick)
            assumption = "공고의 최소·최대 혜택 기준"

        current_total = int(st.session_state.current_amount) + int(st.session_state.owned_asset_amount)
        quick_plan = calculate_goal_plan(
            pd.DataFrame([quick]),
            target_amount=int(st.session_state.target_amount),
            current_amount=current_total,
            remaining_months=int(st.session_state.remaining_months),
        )
        original_monthly = max(
            (quick_plan.target_amount - quick_plan.current_amount + quick_plan.remaining_months - 1)
            // quick_plan.remaining_months,
            0,
        )
        st.markdown(
            f"""
            <div class="quick-plan">
              <div class="eyebrow">한눈에 보는 맞춤 돈 마련 플랜</div>
              <h2>{format_money(original_monthly)}씩 모으던 목표를<br>{escape(str(quick['category']))} 기회로 월 {format_money(quick_plan.monthly_required)}까지 낮출 수 있어요</h2>
              <div class="quick-plan-grid">
                <div class="quick-plan-step"><span>1 · 받을 기회</span><b>{escape(str(quick['category']))}</b></div>
                <div class="quick-plan-step"><span>2 · 예상 수입</span><b>{escape(income_text)}</b></div>
                <div class="quick-plan-step"><span>3 · 필요한 저축</span><b>월 {format_money(quick_plan.monthly_required)}</b></div>
              </div>
              <div class="quick-plan-note">{int(st.session_state.profile_grade)}학년 · {escape(assumption)} · 목표 {format_money(quick_plan.target_amount)} · {quick_plan.remaining_months}개월 기준의 세전 단순 추정입니다.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.button(
            "이 플랜으로 자세히 계산하기",
            key="home-quick-plan",
            type="primary",
            width="stretch",
            on_click=start_quick_plan,
            args=(quick_id, preview_hours),
        )
    else:
        st.markdown(
            '<div class="empty-state">현재 조건으로 바로 계산할 수 있는 비경쟁형 경제기회가 없습니다.<br>조건을 넓히거나 전체 공고를 확인해보세요.</div>',
            unsafe_allow_html=True,
        )

    st.markdown(
        f'<div class="demo-note">{escape(opportunity_data_note())}</div>',
        unsafe_allow_html=True,
    )
    render_profile_controls(ranked)

    render_section_head("RECOMMENDED", "지금 확인할 경제기회", "내 조건과 마감일을 함께 반영한 추천입니다.")
    for _, row in eligible.head(3).iterrows():
        render_opportunity_row(row, prefix="home")
    st.button("자꾸찾아 전체 보기", width="stretch", on_click=go_to, args=("경제기회",))

    render_section_head("NEXT STEP", "모은 돈의 다음 경로", "목표가 있다면 계획하고, 관심이 있다면 시장을 탐색하세요.")
    goal_col, market_col = st.columns(2, gap="large")
    target = int(st.session_state.target_amount)
    current = int(st.session_state.current_amount) + int(st.session_state.owned_asset_amount)
    progress = min(current / target, 1.0) if target else 0
    with goal_col:
        st.markdown(
            f"""
            <div class="soft-card">
              <div class="label">나의 선택형 목표</div>
              <div class="big">목표까지 {format_money(max(target-current, 0))}</div>
              <div class="desc">기회를 목표에 담으면 매달 필요한 저축액이 어떻게 달라지는지 보여드려요.</div>
              <div class="progress-track"><div class="progress-fill" style="width:{progress*100:.0f}%"></div></div>
              <div class="progress-meta"><span>{format_money(current)}</span><span>{format_money(target)}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.button("자꾸모아 열기", key="home-goal", type="primary", width="stretch", on_click=go_to, args=("목표계획",))
    with market_col:
        market = market_snapshot_summary(alternatives)
        st.markdown(
            f"""
            <div class="soft-card">
              <div class="label">대체자산 실제 시세 스냅샷</div>
              <div class="big">{market['assets']}개 품목 · {market['sources']}개 출처</div>
              <div class="desc">서로 다른 통화와 가격 기준을 억지로 합치지 않고 품목별 출처와 기준일을 함께 보여드려요.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.button("자꾸봐 둘러보기", key="home-market", width="stretch", on_click=go_to, args=("대체자산",))

    st.button("자꾸아껴 · 맞춤 금융상품 찾기", key="home-check-cards", width="stretch", on_click=go_to, args=("체크카드",))
    render_kku_story()


def render_opportunity_list(ranked: pd.DataFrame) -> None:
    st.markdown(
        '<div class="hero"><div class="eyebrow">자꾸찾아 · OPPORTUNITY</div>'
        '<h1>내 조건에 맞는<br><span>경제기회를 모아봤어요</span></h1>'
        '<div class="lead">장학금·근로·공모전·교내 활동을 마감일과 예상 혜택 기준으로 비교하세요.</div></div>',
        unsafe_allow_html=True,
    )
    render_profile_controls(ranked)
    search_col, category_col, deadline_col, sort_col = st.columns([1.7, 1, 1, 1])
    with search_col:
        query = st.text_input(
            "경제기회 검색",
            placeholder="공고명, 담당 부서, 지역 조건 검색",
            key="opportunity_search",
        )
    with category_col:
        selected_categories = st.multiselect(
            "카테고리",
            sorted(ranked["category"].dropna().unique().tolist()),
            key="opportunity_category_filter",
            placeholder="전체 카테고리",
        )
    with deadline_col:
        deadline_filter = st.selectbox(
            "마감 범위",
            ["진행 중 전체", "7일 이내", "14일 이내", "최근 마감 포함"],
            index=3,
            key="opportunity_deadline_filter",
        )
    with sort_col:
        sort_by = st.selectbox(
            "정렬",
            ["추천순", "마감 임박순", "혜택 큰 순"],
            key="opportunity_sort",
        )

    deadline_days = {"7일 이내": 7, "14일 이내": 14}.get(deadline_filter)
    filtered = filter_opportunities(
        ranked,
        query=query,
        categories=selected_categories,
        sort_by=sort_by,
        include_closed=deadline_filter == "최근 마감 포함",
        deadline_within_days=deadline_days,
    )
    eligible = filtered[filtered["eligible"]]
    condition_check = filtered[~filtered["eligible"]]
    st.caption(f"현재 조건과 필터에서 총 {len(filtered)}개의 경제기회를 확인할 수 있습니다.")
    render_section_head("MATCHED", f"지원 가능한 기회 {len(eligible)}개", "추천 점수와 마감일을 함께 반영했습니다.")
    if eligible.empty:
        st.markdown('<div class="empty-state">현재 조건에 맞는 기회가 없습니다.<br>상단에서 조건을 넓혀보세요.</div>', unsafe_allow_html=True)
    else:
        for _, row in eligible.iterrows():
            render_opportunity_row(row, prefix="opportunity-list")
    if not condition_check.empty:
        render_section_head(
            "CHECK CONDITIONS",
            f"추가 조건·마감을 확인할 기회 {len(condition_check)}개",
            "학년·지역·활동시간이 맞지 않거나 이미 마감된 공고입니다.",
        )
        for _, row in condition_check.iterrows():
            render_opportunity_row(row, prefix="condition-check")


def render_opportunity_detail(ranked: pd.DataFrame) -> None:
    st.markdown('<div id="opportunity-detail-top"></div>', unsafe_allow_html=True)
    if st.session_state.pop("opportunity_scroll_top", False):
        scroll_nonce = int(st.session_state.get("opportunity_scroll_nonce", 0))
        scroll_html = f"<!-- scroll-request:{scroll_nonce} -->" + """
            <script>
              const scrollTop = () => {
                const doc = window.parent.document;
                const detailTop = doc.querySelector('#opportunity-detail-top');
                const main = doc.querySelector('[data-testid="stMain"]');
                const appView = doc.querySelector('[data-testid="stAppViewContainer"]');
                const block = doc.querySelector('[data-testid="stMainBlockContainer"]');
                [main, appView, doc.scrollingElement, doc.documentElement, doc.body]
                  .filter(Boolean)
                  .forEach((element) => {
                    element.scrollTop = 0;
                    if (element.scrollTo) {
                      element.scrollTo({ top: 0, left: 0, behavior: 'auto' });
                    }
                  });
                (block || detailTop)?.scrollIntoView({ block: 'start', behavior: 'auto' });
                window.parent.scrollTo({ top: 0, left: 0, behavior: 'auto' });
              };
              [0, 80, 200, 450].forEach((delay) =>
                window.parent.setTimeout(scrollTop, delay)
              );
            </script>
        """
        components.html(
            scroll_html,
            height=0,
        )

    selected_id = st.session_state.selected_opportunity
    matches = ranked[ranked["id"].astype(str) == selected_id]
    row = matches.iloc[0] if not matches.empty else ranked.iloc[0]
    opportunity_id = str(row["id"])
    is_closed = bool(row.get("is_closed", False))
    deadline = (
        "공고 원문 확인"
        if pd.isna(row["deadline"])
        else pd.Timestamp(row["deadline"]).strftime("%Y년 %m월 %d일")
    )
    weekly_hours = "해당 없음" if int(row["weekly_hours"]) == 0 else f"{int(row['weekly_hours'])}시간"
    region_requirement = region_requirement_label(row)
    detail_deadline_class = "pill red" if is_closed else "pill"
    detail_match_pill = (
        ""
        if is_closed
        else f'<span class="pill green">{int(row["match_score"])}% 일치</span>'
    )

    st.button("← 경제기회 목록", key="opportunity-back", on_click=close_opportunity)
    st.markdown('<div class="eyebrow" style="margin-top:1.35rem">OPPORTUNITY DETAIL</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="detail-hero">
          <div class="op-tags"><span class="pill blue">{escape(str(row['category']))}</span><span class="{detail_deadline_class}">{escape(deadline_label(row['deadline']))}</span>{detail_match_pill}</div>
          <h1>{escape(clean_title(row['title']))}</h1>
          <div class="lead">{escape(str(row['organization']))} · {escape(str(row['summary']))}</div>
          <div class="detail-amount">{escape(str(row['benefit_type']))} · {escape(opportunity_amount(row))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    info, action = st.columns([1.65, 1], gap="large")
    with info:
        st.markdown(
            f"""
            <div class="fact-list">
              <div class="fact-row"><span>신청 대상</span><b>{escape(str(row['eligible_grades']).replace('|', '·'))}학년</b></div>
              <div class="fact-row"><span>지역 조건</span><b>{escape(region_requirement)}</b></div>
              <div class="fact-row"><span>마감일</span><b>{deadline}</b></div>
              <div class="fact-row"><span>활동 기간</span><b>{escape(str(row['duration']))}</b></div>
              <div class="fact-row"><span>주당 활동시간</span><b>{weekly_hours}</b></div>
              <div class="fact-row"><span>선발 방식</span><b>{escape(str(row['competition']))}</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with action:
        st.markdown(
            f'<div class="reason-box"><b>나에게 추천된 이유</b><p>{escape(str(row["match_reason"]))}</p></div>',
            unsafe_allow_html=True,
        )
        if is_closed:
            st.button(
                "신청이 마감된 공고예요",
                key=f"detail-goal-closed-{opportunity_id}",
                width="stretch",
                disabled=True,
            )
            st.caption("마감된 공고는 목표금액 계산에 포함하지 않습니다.")
        elif bool(row["eligible"]):
            already_added = opportunity_id in st.session_state.goal_opportunities
            st.button(
                "목표계획에서 확인" if already_added else "목표계획에 담기",
                key=f"detail-goal-{opportunity_id}",
                type="primary",
                width="stretch",
                on_click=add_to_goal,
                args=(opportunity_id,),
            )
        else:
            st.button(
                "현재 조건으로는 담을 수 없어요",
                key=f"detail-goal-disabled-{opportunity_id}",
                width="stretch",
                disabled=True,
            )
            st.caption("학년·지역·거주·활동시간 조건을 먼저 확인해 주세요.")
        favorite = opportunity_id in st.session_state.favorites
        st.button(
            "관심 목록에서 제거" if favorite else "관심 기회로 저장",
            key=f"detail-fav-{opportunity_id}",
            width="stretch",
            on_click=toggle_opportunity,
            args=(opportunity_id,),
        )
        source_url = row.get("source_url")
        if isinstance(source_url, str) and source_url.startswith("http"):
            st.link_button("공식 공고 확인", source_url, width="stretch")
        else:
            st.caption("실데이터 교체 시 공식 공고 링크가 표시됩니다.")

    render_section_head("MORE FOR YOU", "다른 추천 기회")
    for _, other in ranked[ranked["id"] != row["id"]].head(4).iterrows():
        render_opportunity_row(other, prefix="detail-list")


def render_goal_plan(ranked: pd.DataFrame, opportunities: pd.DataFrame, savings: pd.DataFrame) -> None:
    st.markdown('<div class="eyebrow">자꾸모아 · GOAL PLAN</div>', unsafe_allow_html=True)
    st.title("기회를 목표금액으로 연결해보세요")
    st.markdown('<div class="lead">목표는 선택사항입니다. 경쟁형 상금은 확정 수입과 분리해서 계산합니다.</div>', unsafe_allow_html=True)

    added_id = st.session_state.pop("goal_added_id", None)
    if added_id:
        added = ranked[ranked["id"].astype(str) == str(added_id)]
        if not added.empty:
            st.success(f"‘{clean_title(added.iloc[0]['title'])}’을 목표계획에 담았습니다.")

    with st.expander("목표 금액과 현재 자산 수정", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.number_input("목표 금액", min_value=100_000, step=100_000, key="target_amount")
        with c2:
            st.number_input("현재 현금·예금", min_value=0, step=50_000, key="current_amount")
        with c3:
            st.number_input("보유 대체자산 평가액", min_value=0, step=50_000, key="owned_asset_amount")
        with c4:
            st.number_input("남은 기간(개월)", min_value=1, max_value=60, key="remaining_months")
        st.caption("카드·레고처럼 실제로 보유한 자산은 지금 처분할 때 받을 수 있다고 판단한 금액만 입력하세요.")

    selected_ids = {str(value) for value in st.session_state.goal_opportunities}
    selected_ranked = ranked[ranked["id"].astype(str).isin(selected_ids)]
    valid_selected = selected_ranked[selected_ranked["eligible"]]
    invalid_selected = selected_ranked[~selected_ranked["eligible"]]

    render_section_head(
        "INCOME PATH",
        f"목표에 담은 경제기회 {len(selected_ranked)}개",
        "선택한 기회가 현재 조건에 맞는지 다시 확인하고 계획에 반영합니다.",
    )
    if not invalid_selected.empty:
        blocked_titles = ", ".join(clean_title(title) for title in invalid_selected["title"].head(2))
        st.warning(
            f"현재 입력 조건과 맞지 않는 {len(invalid_selected)}개 기회는 계산에서 제외했습니다: {blocked_titles}"
        )

    eligible = ranked[ranked["eligible"]]
    selected_first = pd.concat(
        [
            eligible[eligible["id"].astype(str).isin(selected_ids)],
            eligible[~eligible["id"].astype(str).isin(selected_ids)].head(6),
        ]
    ).drop_duplicates(subset="id")
    checkbox_cols = st.columns(2)
    for index, (_, row) in enumerate(selected_first.iterrows()):
        opportunity_id = str(row["id"])
        key = f"goal-check-{opportunity_id}"
        if key not in st.session_state:
            st.session_state[key] = opportunity_id in st.session_state.goal_opportunities
        with checkbox_cols[index % 2]:
            st.checkbox(
                f"{clean_title(row['title'])} · {opportunity_amount(row)}",
                key=key,
                on_change=sync_goal_check,
                args=(opportunity_id, key),
            )

    if not invalid_selected.empty:
        with st.expander("조건이 맞지 않아 제외된 기회 정리"):
            for _, row in invalid_selected.iterrows():
                opportunity_id = str(row["id"])
                key = f"goal-check-{opportunity_id}"
                if key not in st.session_state:
                    st.session_state[key] = True
                st.checkbox(
                    f"{clean_title(row['title'])} · {row['match_reason']}",
                    key=key,
                    on_change=sync_goal_check,
                    args=(opportunity_id, key),
                )

    selected = opportunities[
        opportunities["id"].astype(str).isin(valid_selected["id"].astype(str))
    ].copy()
    hourly_mask = selected["amount_note"].fillna("").str.contains("시급") & selected["amount_min"].eq(0)
    if hourly_mask.any():
        st.markdown("**시급형 근로기회 예상액 설정**")
        st.caption("공고에 총 근로시간이 없어 아래 가정으로 세전 근로수입 범위를 계산합니다.")
        work_hours, work_months = st.columns(2)
        with work_hours:
            st.number_input(
                "주당 예상 근로시간",
                min_value=1,
                max_value=40,
                step=1,
                key="work_hours_per_week",
            )
        with work_months:
            st.number_input(
                "예상 근로 기간(개월)",
                min_value=1,
                max_value=12,
                step=1,
                key="work_months",
            )

        estimate_notes: list[str] = []
        for index, row in selected[hourly_mask].iterrows():
            estimate = calculate_hourly_income(
                row["amount_note"],
                weekly_hours=int(st.session_state.work_hours_per_week),
                months=int(st.session_state.work_months),
            )
            if estimate is None:
                continue
            selected.at[index, "amount_min"] = estimate.income_min
            selected.at[index, "amount_max"] = estimate.income_max
            estimate_notes.append(
                f"{clean_title(row['title'])}: 약 {format_money(estimate.income_min)}–{format_money(estimate.income_max)}"
            )
        if estimate_notes:
            st.info(" · ".join(estimate_notes))

    liquid_amount = int(st.session_state.current_amount)
    owned_asset_amount = int(st.session_state.owned_asset_amount)
    current_total = liquid_amount + owned_asset_amount
    plan = calculate_goal_plan(
        selected,
        target_amount=int(st.session_state.target_amount),
        current_amount=current_total,
        remaining_months=int(st.session_state.remaining_months),
    )
    contribution = plan.current_amount + plan.expected_min
    progress = min(contribution / plan.target_amount, 1.0) if plan.target_amount else 0
    scenarios = compare_goal_scenarios(plan)

    render_section_head("PLAN RESULT", "현재 계획으로 가능한 경로")
    result, impact = st.columns([1.4, 1], gap="large")
    with result:
        st.markdown(
            f"""
            <div class="soft-card">
              <div class="label">목표까지 남은 금액</div>
              <div class="goal-total">{format_money(plan.base_gap)}</div>
              <div class="goal-sub">현금·예금, 보유 대체자산과 비경쟁형 기회의 최소 금액을 반영했습니다.</div>
              <div class="progress-track"><div class="progress-fill" style="width:{progress*100:.0f}%"></div></div>
              <div class="progress-meta"><span>{progress*100:.0f}% 마련 가능</span><span>{format_money(plan.target_amount)}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with impact:
        st.markdown(
            f"""
            <div class="soft-card">
              <div class="label">매달 필요한 저축액</div>
              <div class="goal-total">{format_money(plan.monthly_required)}</div>
              <div class="impact-card"><b>경제기회 예상 {format_money(plan.expected_min)} ~ {format_money(plan.expected_max)}</b><p>도전 가능한 경쟁형 상금은 최대 {format_money(plan.challenge_max)}이며 기본 계획에는 포함하지 않았어요.</p></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if plan.base_gap == 0:
        st.success("현재 자산과 선택한 경제기회만으로 목표를 채울 수 있어요. 추가 근로나 저축은 필수가 아닙니다.")
    else:
        st.info(
            f"목표까지 {format_money(plan.base_gap)}이 더 필요해요. "
            f"남은 {plan.remaining_months}개월 동안 월 {format_money(plan.monthly_required)}씩 마련하면 됩니다."
        )

    st.markdown(
        f"""
        <div class="scenario-grid">
          <div class="scenario-card">
            <div class="label">경제기회 없이 저축</div>
            <div class="amount">월 {format_money(scenarios.baseline_monthly)}</div>
            <div class="desc">현금·예금과 보유 대체자산을 반영한 출발점</div>
          </div>
          <div class="scenario-card active">
            <div class="label">선택한 기회 반영</div>
            <div class="amount">월 {format_money(scenarios.planned_monthly)}</div>
            <div class="desc">비경쟁형 기회의 최소 혜택을 반영한 기본 계획</div>
          </div>
          <div class="scenario-card">
            <div class="label">경쟁형 기회까지 성공 시</div>
            <div class="amount">월 {format_money(scenarios.optimistic_monthly)}</div>
            <div class="desc">상금까지 받은 경우의 가능성 시나리오</div>
          </div>
        </div>
        <div class="scenario-impact">선택한 경제기회로 매달 필요한 저축액을 {format_money(scenarios.monthly_reduction)} 줄일 수 있어요.</div>
        """,
        unsafe_allow_html=True,
    )

    savings_total = plan.monthly_required * plan.remaining_months
    planned_total = min(plan.current_amount + plan.expected_min + savings_total, plan.target_amount)
    st.markdown(
        f"""
        <div class="path-grid">
          <div class="path-step"><span>1 · 지금 가진 자산</span><b>{format_money(plan.current_amount)}</b><small>현금·예금 {format_money(liquid_amount)} + 대체자산 {format_money(owned_asset_amount)}</small></div>
          <div class="path-step"><span>2 · 선택한 경제기회</span><b>최소 {format_money(plan.expected_min)}</b><small>조건 충족·선발 시 받을 수 있는 비경쟁형 혜택</small></div>
          <div class="path-step"><span>3 · 남은 기간 저축</span><b>{format_money(plan.monthly_required)} × {plan.remaining_months}개월</b><small>목표 부족분을 기간으로 나눈 월 적립액</small></div>
          <div class="path-step"><span>4 · 예상 도달 금액</span><b>{format_money(planned_total)}</b><small>경쟁형 상금은 포함하지 않은 기본 경로</small></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_section_head(
        "SAVINGS",
        "내 계획에 가까운 실제 적금",
        "목표 기간·월 납입 가능 여부·기본금리를 먼저 보고, 우대금리는 조건을 따로 확인합니다.",
    )
    st.caption(
        "은행 공식 페이지에서 확인한 세전 금리 스냅샷입니다. 예상이자는 매월 같은 금액을 납입하는 단순 비교값이며, "
        "가입 전 기준일과 최신 상품설명서를 반드시 다시 확인하세요."
    )
    recommendations = recommend_savings(
        savings,
        remaining_months=int(st.session_state.remaining_months),
        monthly_budget=int(plan.monthly_required),
    ).head(4)
    for _, product in recommendations.iterrows():
        term_min = int(product["min_term_months"])
        term_max = int(product["max_term_months"])
        term_label = f"{term_min}개월" if term_min == term_max else f"{term_min}–{term_max}개월"
        monthly_label = (
            f"월 {format_money(product['min_monthly'])}부터"
            if int(product["min_monthly"]) > 0
            else f"월 최대 {format_money(product['max_monthly'])}"
        )
        fit_notes = [f"목표 {int(product['matched_term_months'])}개월에 맞춤"]
        if not bool(product["affordable"]):
            fit_notes.append("상품 최소 납입액 기준 확인")
        if not bool(product["within_monthly_limit"]):
            fit_notes.append("월 한도 초과분은 다른 수단과 분산 필요")
        if int(product["condition_level"]) >= 3:
            fit_notes.append("우대조건 확인 중요")

        required_monthly = int(plan.monthly_required)
        projection_monthly = required_monthly
        if required_monthly > 0:
            projection_monthly = max(projection_monthly, int(product["min_monthly"]))
            if int(product["max_monthly"]) > 0:
                projection_monthly = min(projection_monthly, int(product["max_monthly"]))
        matched_term = int(product["matched_term_months"])
        rate_term = int(product["rate_term_months"])
        projection = calculate_savings_projection(
            monthly_contribution=projection_monthly,
            months=rate_term,
            base_rate=float(product["base_rate"]),
            max_rate=float(product["max_rate"]),
        )
        if projection.monthly_contribution <= 0:
            projection_text = "현재 목표는 이미 충족되어 추가 적립이 필요하지 않습니다."
        elif matched_term != rate_term:
            projection_text = (
                f"목표는 {matched_term}개월이지만 공시 금리는 {rate_term}개월 기준입니다. "
                "예상이자는 공식 페이지에서 기간별 금리를 확인하세요."
            )
        else:
            projection_text = (
                f"월 {format_money(projection.monthly_contribution)} × {projection.months}개월 → "
                f"원금 {format_money(projection.principal)} · 세전 이자 약 "
                f"{format_money(projection.base_interest)}–{format_money(projection.max_interest)}"
            )

        name, rate, condition, action = st.columns([2.1, 1, 1.8, 0.8], vertical_alignment="center")
        with name:
            st.markdown(
                f"**{escape(clean_title(product['name']))}**  \n"
                f"<span style='color:#6b7684;font-size:.8rem'>{escape(str(product['provider']))} · {term_label} · {monthly_label}</span>  \n"
                f"<span style='color:#2f7a32;font-size:.76rem'>{escape(' · '.join(fit_notes))}</span>  \n"
                f"<span style='color:#4e5968;font-size:.76rem'>{escape(projection_text)}</span>",
                unsafe_allow_html=True,
            )
        with rate:
            st.markdown(
                f"<div style='text-align:right'><b>기본 {product['base_rate']:.2f}%</b><br>"
                f"<span style='color:#6b7684;font-size:.75rem'>최고 {product['max_rate']:.2f}% · {int(product['rate_term_months'])}개월 기준</span><br>"
                f"<span style='color:#8b95a1;font-size:.72rem'>{escape(str(product['rate_as_of']))}</span></div>",
                unsafe_allow_html=True,
            )
        with condition:
            st.markdown(
                f"<div style='color:#6b7684;font-size:.78rem'><b>우대조건</b><br>{escape(str(product['conditions']))}</div>",
                unsafe_allow_html=True,
            )
        with action:
            st.link_button("공식 확인", str(product["source_url"]), width="stretch")
        st.markdown('<div class="row-divider"></div>', unsafe_allow_html=True)


def render_asset_list(alternatives: pd.DataFrame) -> None:
    st.markdown('<div class="eyebrow">자꾸봐 · ALTERNATIVE MARKET</div>', unsafe_allow_html=True)
    st.title("낯선 자산도, 가격 기준부터 정확하게")
    st.markdown('<div class="lead">레고·TCG·스니커즈·시계·와인의 공개 시장 데이터를 출처와 기준일을 붙여 비교합니다.</div>', unsafe_allow_html=True)
    st.markdown('<div class="demo-note">● 실제 공개 시세 스냅샷 · 원 통화 표시 · 매수 추천 아님</div>', unsafe_allow_html=True)

    categories = ["전체"] + alternatives["category"].drop_duplicates().tolist()
    category = st.radio("자산 종류", categories, horizontal=True, label_visibility="collapsed", key="asset_category")
    view = alternatives if category == "전체" else alternatives[alternatives["category"] == category]
    coverage = market_snapshot_summary(view)
    st.markdown(
        f'<div class="section-head"><div class="eyebrow">VERIFIED SNAPSHOTS</div>'
        f'<div class="market-number">{coverage["assets"]}개 품목</div>'
        f'<p>{escape(category)} · {coverage["sources"]}개 공개 출처 · 품목별 통화와 가격 기준을 그대로 표시합니다.</p></div>',
        unsafe_allow_html=True,
    )

    tcg_view = view[view["category"] == "TCG"]
    if not tcg_view.empty:
        render_section_head(
            "POKÉMON TCG",
            "Call of Legends 카드 시세",
            "실제 고화질 카드 이미지와 카드별 시장가를 함께 확인합니다.",
        )
        columns = st.columns(len(tcg_view), gap="small")
        for column, (_, asset) in zip(columns, tcg_view.iterrows()):
            asset_id = str(asset["id"])
            image_path = asset_image_path(asset)
            card_name = clean_title(asset["item"]).replace("포켓몬 ", "")
            card_number = card_name.rsplit(" ", 1)[-1]
            with column:
                with st.container(border=True):
                    if image_path is not None:
                        st.image(str(image_path), width="stretch")
                    st.markdown(
                        f'<div class="tcg-card-kicker">CALL OF LEGENDS · {escape(card_number)}</div>'
                        f'<div class="tcg-card-name">{escape(card_name)}</div>'
                        f'<div class="tcg-card-price">{format_asset_value(asset["current_value"], asset["currency"])}</div>'
                        f'<div class="tcg-card-meta">미등급 시장가 · {escape(str(asset["as_of"]))}</div>',
                        unsafe_allow_html=True,
                    )
                    st.button("카드 상세", key=f"asset-card-{asset_id}", width="stretch", on_click=open_asset, args=(asset_id,))

    if category in ("전체", "TCG"):
        render_card_scan()

    row_view = view[view["category"] != "TCG"]
    if not row_view.empty:
        render_section_head(
            "OTHER ASSETS" if not tcg_view.empty else "ASSETS",
            "다른 실물·수집 자산",
            "가격 기준이 다르므로 숫자만 단순 비교하지 마세요.",
        )
    for _, asset in row_view.iterrows():
        asset_id = str(asset["id"])
        history = asset_reference_history(asset)
        image_path = asset_image_path(asset)
        has_image = image_path is not None
        visual, info, spark, price, action = st.columns([.65, 2.05, 1.35, 1.05, .9], vertical_alignment="center")
        with visual:
            if has_image:
                st.image(str(image_path), width=90)
            else:
                st.markdown(
                    f'<div class="asset-thumb"><div class="asset-thumb-placeholder">{category_icon(str(asset["category"]))}</div></div>',
                    unsafe_allow_html=True,
                )
        with info:
            st.markdown(
                f'<div class="asset-row"><div class="asset-name">{category_icon(str(asset["category"]))} {escape(clean_title(asset["item"]))}</div>'
                f'<div class="asset-meta">{escape(str(asset["price_basis"]))} · 위험 {escape(str(asset["risk"]))} · 환금성 {escape(str(asset["liquidity"]))}</div></div>',
                unsafe_allow_html=True,
            )
        with spark:
            if history.empty:
                st.caption("현재가 스냅샷만 제공")
            else:
                render_price_chart(history, height=64, compact=True)
        with price:
            change = asset.get("change_percent")
            trend_class = "" if pd.isna(change) else ("positive" if float(change) >= 0 else "negative")
            st.markdown(
                f'<div class="asset-price">{format_asset_value(asset["current_value"], asset["currency"])}</div>'
                f'<div class="asset-delta {trend_class}">{escape(asset_change_text(asset))}</div>'
                f'<div style="color:#8b95a1;font-size:.72rem">{escape(str(asset["as_of"]))}</div>',
                unsafe_allow_html=True,
            )
        with action:
            st.button("자세히", key=f"asset-open-{asset_id}", width="stretch", on_click=open_asset, args=(asset_id,))
        st.markdown('<div class="row-divider"></div>', unsafe_allow_html=True)


def render_card_scan() -> None:
    cards = load_scan_cards()
    render_section_head(
        "PHOTO SCAN",
        "사진으로 카드 시세 찾기",
        f"등록된 카드 {len(cards)}장을 사진으로 알아보고 TCGdex에서 오늘 시세(유럽 Cardmarket 기준)를 불러옵니다. 처음 보는 카드는 «못 찾음»으로 답합니다.",
    )
    source = st.radio("사진 고르기", ["사진 올리기", "카메라로 찍기"], horizontal=True, label_visibility="collapsed", key="scan_source")
    if source == "카메라로 찍기":
        upload = st.camera_input("카드가 화면에 크게, 빛 반사 없이 나오게 찍어 주세요", key="scan_camera")
    else:
        upload = st.file_uploader("카드 사진", type=["jpg", "jpeg", "png", "webp"], key="scan_upload")
    if upload is None:
        st.caption("등록된 카드: " + " · ".join(cards["item"]))
        return

    photo = cv2.imdecode(np.frombuffer(upload.getvalue(), np.uint8), cv2.IMREAD_COLOR)
    if photo is None:
        st.warning("사진을 읽지 못했어요. jpg나 png 사진으로 다시 올려 주세요.")
        return
    matcher = load_card_matcher(tuple(cards["id"]))
    result = matcher.identify(photo)
    shot, matched, info = st.columns([1, .8, 1.2], gap="medium", vertical_alignment="center")
    shot.image(cv2.cvtColor(photo, cv2.COLOR_BGR2RGB), caption="올린 사진", width="stretch")
    if result.card_id is None:
        info.warning("등록된 카드를 찾지 못했어요. 카드가 크게, 빛 반사 없이 나오게 다시 찍어 주세요.")
    else:
        card = cards.set_index("id").loc[result.card_id]
        price = live_card_price(str(card["tcgdex_lang"]), str(card["tcgdex_id"])) or saved_price(card.to_dict())
        freshness = "TCGdex 실시간 조회" if price.live else "저장값 · 실시간 조회 실패"
        matched.image(str(ROOT / card["image_path"]), caption="찾은 카드", width="stretch")
        with info:
            st.markdown(
                f'<div class="tcg-card-kicker">{escape(str(card["edition"]))} · {escape(str(card["card_number"]))} · {escape(str(card["rarity"]))}</div>'
                f'<div class="tcg-card-name">{escape(str(card["item"]))}</div>'
                f'<div class="tcg-card-price">{format_asset_value(price.value, price.currency)}</div>'
                f'<div class="tcg-card-meta">{escape(price.basis)} · {escape(price.as_of)} 기준 · {escape(freshness)}</div>',
                unsafe_allow_html=True,
            )
    with st.expander("판단 근거"):
        st.caption(
            f"가장 잘 맞은 카드의 일치점 {result.inliers}개 · 2위 {result.runner_up}개 "
            f"(기준: {matcher.min_inliers}개 이상이면서 2위의 {matcher.min_margin:g}배 이상)"
        )
        scores = pd.Series(result.scores, name="일치점").rename(index=cards.set_index("id")["item"])
        st.dataframe(scores.sort_values(ascending=False), width="stretch")


def render_asset_detail(alternatives: pd.DataFrame) -> None:
    matches = alternatives[alternatives["id"].astype(str) == st.session_state.selected_asset]
    asset = matches.iloc[0] if not matches.empty else alternatives.iloc[0]
    asset_id = str(asset["id"])
    history = asset_reference_history(asset)
    change = asset.get("change_percent")
    trend_class = "" if pd.isna(change) else ("positive" if float(change) >= 0 else "negative")
    image_path = asset_image_path(asset)
    has_image = image_path is not None

    st.button("← 시장으로 돌아가기", key="asset-back", on_click=close_asset)
    hero = f"""
        <div class="detail-hero">
          <div class="op-tags"><span class="pill blue">{escape(str(asset['category']))}</span><span class="pill">{escape(str(asset['source_name']))}</span></div>
          <h1>{category_icon(str(asset['category']))} {escape(clean_title(asset['item']))}</h1>
          <div class="lead">{escape(str(asset['summary']))}</div>
          <div class="detail-amount">{format_asset_value(asset['current_value'], asset['currency'])} <span class="{trend_class}" style="font-size:1rem">{escape(asset_change_text(asset))}</span></div>
        </div>
        """
    if has_image:
        image_column, detail_column = st.columns([.78, 2.22], gap="large", vertical_alignment="center")
        with image_column:
            st.image(str(image_path), caption=clean_title(asset["item"]), width=260)
            image_credit_url = asset.get("image_source_url")
            image_source = asset.get("image_source")
            if isinstance(image_credit_url, str) and image_credit_url.startswith("http"):
                st.link_button(f"이미지 출처 · {image_source}", image_credit_url, width="stretch")
        with detail_column:
            st.markdown(hero, unsafe_allow_html=True)
            st.caption("카드 이미지와 시세 출처는 서로 다를 수 있으며, 가격은 상태·등급·언어에 따라 크게 달라집니다.")
    else:
        st.markdown(hero, unsafe_allow_html=True)
    if history.empty:
        st.info("이 출처에서는 비교 가능한 기간 변동률을 제공하지 않아 현재 시세만 표시합니다.")
    else:
        render_section_head("REFERENCE CHANGE", f"{asset['change_period']} 변화 요약", "출처가 제공한 변동률로 계산한 시작·현재 두 시점 비교이며, 중간 가격을 추정하지 않습니다.")
        render_price_chart(history, height=280)

    c1, c2, c3, c4 = st.columns(4)
    facts = [
        ("가격 기준", str(asset["price_basis"])),
        ("기준일", str(asset["as_of"])),
        ("환금성", str(asset["liquidity"])),
        ("위험도", str(asset["risk"])),
    ]
    for column, (label, value) in zip([c1, c2, c3, c4], facts):
        with column:
            st.markdown(f'<div class="soft-card"><div class="label">{escape(label)}</div><div class="big" style="font-size:1.05rem">{escape(value)}</div></div>', unsafe_allow_html=True)

    st.markdown(f"**상태 기준:** {escape(str(asset['condition']))}")
    st.link_button(f"{asset['source_name']}에서 원문 확인", str(asset["source_url"]), width="stretch")

    favorite = asset_id in st.session_state.favorite_assets
    st.button(
        "관심 자산에서 제거" if favorite else "관심 자산에 추가",
        key=f"asset-fav-{asset_id}",
        type="primary",
        width="stretch",
        on_click=toggle_asset,
        args=(asset_id,),
    )
    st.markdown('<div class="warning-box">대체자산은 상태·진품 여부·사이즈·보관 비용·거래 수수료에 따라 실제 체결 가격이 달라집니다. 공개 출처의 기준일 스냅샷이며 매수 추천이나 수익 예측이 아닙니다.</div>', unsafe_allow_html=True)


def render_favorites(ranked: pd.DataFrame, alternatives: pd.DataFrame) -> None:
    st.markdown('<div class="eyebrow">자꾸담아 · SAVED</div>', unsafe_allow_html=True)
    st.title("다시 보고 싶은 기회와 자산")
    opportunity_tab, asset_tab = st.tabs(["경제기회", "대체자산"])
    with opportunity_tab:
        favorites = ranked[ranked["id"].astype(str).isin(st.session_state.favorites)]
        if favorites.empty:
            st.markdown('<div class="empty-state">저장한 경제기회가 없습니다.<br>추천 목록에서 관심 기회를 저장해보세요.</div>', unsafe_allow_html=True)
        else:
            for _, row in favorites.iterrows():
                render_opportunity_row(row, prefix="saved")
    with asset_tab:
        favorite_assets = alternatives[alternatives["id"].astype(str).isin(st.session_state.favorite_assets)]
        if favorite_assets.empty:
            st.markdown('<div class="empty-state">저장한 대체자산이 없습니다.<br>시세 상세에서 관심 자산을 추가해보세요.</div>', unsafe_allow_html=True)
        else:
            for _, asset in favorite_assets.iterrows():
                info, action = st.columns([4, 1], vertical_alignment="center")
                with info:
                    st.markdown(
                        f"**{category_icon(str(asset['category']))} {escape(clean_title(asset['item']))}**  \n"
                        f"{format_asset_value(asset['current_value'], asset['currency'])} · {escape(asset_change_text(asset))} · {escape(str(asset['as_of']))}"
                    )
                with action:
                    st.button("시세 보기", key=f"saved-asset-{asset['id']}", width="stretch", on_click=open_asset, args=(str(asset["id"]),))
                st.markdown('<div class="row-divider"></div>', unsafe_allow_html=True)


opportunities, savings, alternatives = load_data()
init_state(opportunities, alternatives)

ranked = rank_opportunities(
    opportunities,
    grade=int(st.session_state.profile_grade),
    residence=str(st.session_state.profile_residence),
    available_hours=int(st.session_state.profile_hours),
    region=str(st.session_state.profile_region),
    interests=list(st.session_state.profile_interests),
)

page = render_header()
if page == "홈":
    render_home(ranked, alternatives)
elif page == "경제기회":
    if st.session_state.opportunity_detail:
        render_opportunity_detail(ranked)
    else:
        render_opportunity_list(ranked)
elif page == "목표계획":
    render_goal_plan(ranked, opportunities, savings)
elif page == "체크카드":
    render_finance(DATA_DIR)
elif page == "대체자산":
    if st.session_state.asset_detail:
        render_asset_detail(alternatives)
    else:
        render_asset_list(alternatives)
elif page == "관심목록":
    render_favorites(ranked, alternatives)

with st.expander("프로젝트 소개와 데이터 안내"):
    st.write(
        "기존 자산관리 서비스가 이미 가진 돈을 어디에 넣을지 안내한다면, "
        "자꾸는 대학생이 장학·근로·공모전으로 돈을 마련하고 입력할 때마다 목표 계획을 갱신하는 단계부터 시작합니다."
    )
    st.caption("현재 MVP에서는 회원가입, 계좌 연동, 자동 매수, 투자수익 예측을 제공하지 않습니다.")

footer_meta = load_opportunity_meta()
footer_source = (
    f"{footer_meta.get('school', '학교')} 공식 공고 기반"
    if footer_meta.get("source_type") == "official_school_notices"
    else f"데모 기준일 {datetime.now(KST).date().isoformat()}"
)
st.markdown(
    f'<div class="footer-note">자꾸 · 대학생 맞춤 자산 다이어리 · {escape(footer_source)} · 원문과 최신 조건을 반드시 확인하세요.</div>',
    unsafe_allow_html=True,
)
