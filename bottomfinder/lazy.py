"""화면부터 보여 주고, 늦게 오는 자료는 도착하는 대로 채우는 도우미 (swr 캐시 위에서 동작).

gather(이름, {칸: (저장 이름, 받는 함수, 새것 기준 초, 지난 것이라도 보여 줄 초)}) → ({칸: 값 또는 None}, 아직 기다리는 칸 목록)
 - 받아 둔 것이 있으면 바로 돌려주고, 없으면 처음 한 번만 wait 초 기다린다.
 - 못 온 칸이 있으면 2초마다 살펴보다가 하나라도 오면 화면을 다시 그린다. limit 번(약 1분 반)을 넘기면 그만 기다린다.
"""
from __future__ import annotations

import time

import streamlit as st

from . import swr as SWR


def _ready(key: str, stale: float) -> bool:
    a = SWR.age(key)
    return a is not None and a < stale


def gather(name: str, jobs: dict, wait: float = 1.5, limit: int = 45) -> tuple[dict, list]:
    got = {k: SWR.get(*spec, block=False) for k, spec in jobs.items()}
    kp, kn = f"_lz_{name}_p", f"_lz_{name}_n"
    miss = [k for k, v in got.items() if v is None]
    if miss and kp not in st.session_state:                 # 이 사람이 이 화면을 처음 열 때만 잠깐 기다림
        end = time.time() + wait
        while miss and time.time() < end:
            time.sleep(0.1)
            for k in miss:
                if _ready(jobs[k][0], jobs[k][3]):
                    got[k] = SWR.get(*jobs[k], block=False)
            miss = [k for k in miss if got[k] is None]
    if miss != st.session_state.get(kp):
        st.session_state[kp], st.session_state[kn] = miss, 0
    if not miss or st.session_state[kn] >= limit:
        return got, []

    @st.fragment(run_every=2)
    def _poll():
        st.session_state[kn] = n = st.session_state.get(kn, 0) + 1
        if n == limit or (n < limit and any(_ready(jobs[k][0], jobs[k][3]) for k in miss)):
            st.rerun(scope="app")
    _poll()
    return got, miss
