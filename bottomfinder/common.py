"""화면 모듈(views/*) 공용 도우미 — app.py 와 같은 색·숫자 형식을 쓰기 위해 모아 둔 것."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd
import streamlit as st

from . import scoring as S

from . import theme as _TH
UP, DOWN = _TH.UP, _TH.DOWN          # 한국식: 오름·수익 빨강, 내림·손실 파랑 (theme.py 한곳에서 관리)
CUR_SYM = {"USD": "$", "KRW": "₩", "JPY": "¥", "CNY": "¥", "HKD": "HK$"}
MARKET_KO = {"us": "미국", "kr": "한국", "jp": "일본", "cn": "중국", "hk": "홍콩", "crypto": "코인"}
MARKET_CUR = {"us": "USD", "kr": "KRW", "jp": "JPY", "cn": "CNY", "hk": "HKD", "crypto": "USD"}


def score_color(s):
    return S.grade(s)[1]


def top_color(s):
    if s is None:
        return "#78909C"
    return "#FF1744" if s >= 70 else "#FF9100" if s >= 55 else "#FFD600" if s >= 40 else "#78909C"


def chg_color(x) -> str:
    return UP if (x or 0) >= 0 else DOWN


def fmt(x, d=2):
    if x is None or (isinstance(x, float) and (np.isnan(x) or np.isinf(x))):
        return "-"
    if d >= 2 and 0 < abs(x) < 1:
        d = 4 if abs(x) >= 0.01 else 8
    return f"{x:,.{d}f}"


def fmt_px(x) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:,.2f}" if abs(x) >= 1 else f"{x:,.6f}"


def fmt_krw(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "-"
    a = abs(v)
    s = "-" if v < 0 else ""
    if a >= 1e8:
        return f"{s}{a / 1e8:,.2f}억원"
    if a >= 1e4:
        return f"{s}{a / 1e4:,.0f}만원"
    return f"{s}{a:,.0f}원"


def card(title: str, value: str, sub: str = "", color: str = "#E6E8EE") -> str:
    return (f"<div class='card'><h4>{title}</h4><div class='v' style='color:{color};font-size:22px'>{value}</div>"
            f"<div class='small'>{sub}</div></div>")


def cards(items: list[tuple]):
    """[(제목, 값, 보조, 색)] 을 한 줄 카드로 (모바일에서는 자동 줄바꿈)."""
    cols = st.columns(len(items))
    for col, it in zip(cols, items):
        col.markdown(card(*it), unsafe_allow_html=True)


def disclaimer():
    st.caption("공개 데이터를 규칙대로 계산한 참고 지표입니다. 미래 수익을 보장하지 않으며 투자 권유가 아닙니다.")


def csv_button(df: pd.DataFrame, name: str, label: str = "⬇ CSV", key: str | None = None):
    st.download_button(label, df.to_csv(index=False).encode("utf-8-sig"), file_name=f"{name}.csv", mime="text/csv",
                       key=key or f"csv_{name}")


def excel_button(df: pd.DataFrame | dict, name: str, label: str = "⬇ 엑셀", key: str | None = None):
    """엑셀(.xlsx) 내려받기. openpyxl 이 없으면 CSV 로 대체."""
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            if isinstance(df, dict):
                for sh, d in df.items():
                    d.to_excel(xw, sheet_name=str(sh)[:31], index=False)
            else:
                df.to_excel(xw, sheet_name="data", index=False)
        st.download_button(label, buf.getvalue(), file_name=f"{name}.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=key or f"xlsx_{name}")
    except Exception:
        first = next(iter(df.values())) if isinstance(df, dict) else df
        csv_button(first, name, label.replace("엑셀", "CSV"), key=key)


def goto(ticker: str, page: str = "종목 분석"):
    """다른 화면에서 종목 상세 분석으로 이동."""
    st.session_state["goto"] = (page, ticker)
    st.rerun(scope="app")
