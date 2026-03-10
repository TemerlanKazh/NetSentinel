"""
NetSentinel — Streamlit Dashboard
Интерактивный дашборд для визуализации времени отклика HTTP-ресурсов.
"""

import time
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from checker.http_checker import check_url, validate_url, Status

# ── Page config ──────────────────────────────────────────────────────

st.set_page_config(
    page_title="NetSentinel Dashboard",
    page_icon="🛡️",
    layout="wide",
)

# ── Custom CSS ───────────────────────────────────────────────────────

st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.2rem;
        border-radius: 12px;
        color: white;
        text-align: center;
    }
    .metric-card h2 { margin: 0; font-size: 2rem; }
    .metric-card p  { margin: 0; opacity: 0.85; font-size: 0.9rem; }
    .ok-card  { background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); }
    .err-card { background: linear-gradient(135deg, #eb3349 0%, #f45c43 100%); }
    .avg-card { background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%); }
</style>
""", unsafe_allow_html=True)

# ── Session state ────────────────────────────────────────────────────

if "history" not in st.session_state:
    # DataFrame: url, status, status_code, response_time_ms, error, timestamp, run_id
    st.session_state.history = pd.DataFrame(
        columns=["url", "status", "status_code", "response_time_ms", "error", "timestamp", "run_id"]
    )
    st.session_state.run_counter = 0

# ── Sidebar ──────────────────────────────────────────────────────────

with st.sidebar:
    st.header("⚙️ Настройки")

    urls_text = st.text_area(
        "Список URL (по одному на строку)",
        value="https://google.com\nhttps://github.com\nhttps://stackoverflow.com\nhttps://python.org\nhttps://httpbin.org/delay/1",
        height=180,
    )

    method = st.selectbox("HTTP-метод", ["GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
    timeout = st.slider("Таймаут (сек)", min_value=1, max_value=60, value=10)
    repeat = st.number_input("Количество замеров", min_value=1, max_value=20, value=1)

    run_btn = st.button("🚀 Запустить проверку", use_container_width=True, type="primary")

    st.divider()
    if st.button("🗑️ Очистить историю", use_container_width=True):
        st.session_state.history = pd.DataFrame(
            columns=["url", "status", "status_code", "response_time_ms", "error", "timestamp", "run_id"]
        )
        st.session_state.run_counter = 0
        st.rerun()

# ── Run checks ───────────────────────────────────────────────────────

st.title("🛡️ NetSentinel Dashboard")

if run_btn:
    urls = [u.strip() for u in urls_text.splitlines() if u.strip()]
    if not urls:
        st.warning("Введите хотя бы один URL.")
    else:
        invalid = [u for u in urls if not validate_url(u)]
        if invalid:
            st.error(f"Невалидные URL: {', '.join(invalid)}")
        else:
            progress = st.progress(0, text="Проверка…")
            total_ops = len(urls) * repeat
            done = 0

            for r in range(repeat):
                st.session_state.run_counter += 1
                run_id = st.session_state.run_counter
                for url in urls:
                    result = check_url(url, timeout=float(timeout), method=method)
                    row = pd.DataFrame([{
                        "url": result.url,
                        "status": result.status.value,
                        "status_code": result.status_code,
                        "response_time_ms": result.response_time_ms,
                        "error": result.error_message or "",
                        "timestamp": datetime.now(),
                        "run_id": run_id,
                    }])
                    st.session_state.history = pd.concat(
                        [st.session_state.history, row], ignore_index=True
                    )
                    done += 1
                    progress.progress(done / total_ops, text=f"Проверено {done}/{total_ops}")

            progress.empty()
            st.success(f"Готово! Проверено {total_ops} запросов.")

# ── Dashboard ────────────────────────────────────────────────────────

df = st.session_state.history

if df.empty:
    st.info("Нажмите **🚀 Запустить проверку** в боковой панели, чтобы начать.")
    st.stop()

# Force numeric type
df["response_time_ms"] = pd.to_numeric(df["response_time_ms"], errors="coerce")

# ── KPI cards ────────────────────────────────────────────────────────

ok_count = len(df[df["status"] == "OK"])
err_count = len(df[df["status"] != "OK"])
avg_time = df["response_time_ms"].mean()
max_time = df["response_time_ms"].max()

c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(f'<div class="metric-card ok-card"><h2>{ok_count}</h2><p>Успешных</p></div>', unsafe_allow_html=True)
with c2:
    st.markdown(f'<div class="metric-card err-card"><h2>{err_count}</h2><p>Ошибок</p></div>', unsafe_allow_html=True)
with c3:
    st.markdown(f'<div class="metric-card avg-card"><h2>{avg_time:.0f} ms</h2><p>Среднее время</p></div>', unsafe_allow_html=True)
with c4:
    st.markdown(f'<div class="metric-card"><h2>{max_time:.0f} ms</h2><p>Макс. время</p></div>', unsafe_allow_html=True)

st.markdown("")

# ── Charts ───────────────────────────────────────────────────────────

tab1, tab2, tab3, tab4 = st.tabs(["📊 Время отклика", "📈 По замерам", "🥧 Статусы", "📋 Таблица"])

with tab1:
    ok_df = df[df["status"] == "OK"]
    if ok_df.empty:
        st.warning("Нет успешных ответов для построения графика.")
    else:
        fig = px.bar(
            ok_df,
            x="url",
            y="response_time_ms",
            color="url",
            title="Время отклика по сайтам",
            labels={"response_time_ms": "Время (мс)", "url": "URL"},
            barmode="group",
        )
        fig.update_layout(
            xaxis_tickangle=-30,
            showlegend=False,
            height=480,
            template="plotly_white",
        )
        # Горизонтальная линия среднего
        fig.add_hline(
            y=avg_time, line_dash="dash", line_color="red",
            annotation_text=f"Среднее: {avg_time:.0f} ms",
        )
        st.plotly_chart(fig, use_container_width=True)

with tab2:
    ok_df = df[df["status"] == "OK"]
    if ok_df.empty or ok_df["run_id"].nunique() < 1:
        st.info("Запустите несколько замеров, чтобы увидеть динамику.")
    else:
        fig2 = px.line(
            ok_df,
            x="run_id",
            y="response_time_ms",
            color="url",
            markers=True,
            title="Динамика времени отклика по замерам",
            labels={"response_time_ms": "Время (мс)", "run_id": "Замер №", "url": "URL"},
        )
        fig2.update_layout(height=480, template="plotly_white")
        st.plotly_chart(fig2, use_container_width=True)

with tab3:
    status_counts = df["status"].value_counts().reset_index()
    status_counts.columns = ["status", "count"]
    color_map = {"OK": "#38ef7d", "ERROR": "#f45c43", "TIMEOUT": "#f7971e", "INVALID_URL": "#bbb"}
    fig3 = px.pie(
        status_counts,
        values="count",
        names="status",
        title="Распределение статусов",
        color="status",
        color_discrete_map=color_map,
        hole=0.4,
    )
    fig3.update_layout(height=420)
    st.plotly_chart(fig3, use_container_width=True)

with tab4:
    display_df = df[["url", "status", "status_code", "response_time_ms", "error", "timestamp", "run_id"]].copy()
    display_df.columns = ["URL", "Статус", "Код", "Время (мс)", "Ошибка", "Время проверки", "Замер"]
    st.dataframe(display_df, use_container_width=True, hide_index=True)

# ── Per-site details ─────────────────────────────────────────────────

st.divider()
st.subheader("🔍 Детали по сайту")

unique_urls = df["url"].unique().tolist()
selected_url = st.selectbox("Выберите URL", unique_urls)

site_df = df[df["url"] == selected_url]
ok_site = site_df[site_df["status"] == "OK"]

col_a, col_b, col_c = st.columns(3)
with col_a:
    st.metric("Запросов", len(site_df))
with col_b:
    st.metric("Успешных", len(ok_site))
with col_c:
    if not ok_site.empty:
        st.metric("Среднее время", f"{ok_site['response_time_ms'].mean():.1f} ms")
    else:
        st.metric("Среднее время", "—")

if not ok_site.empty and len(ok_site) > 1:
    fig4 = px.area(
        ok_site,
        x="run_id",
        y="response_time_ms",
        title=f"Время отклика — {selected_url}",
        labels={"response_time_ms": "Время (мс)", "run_id": "Замер №"},
    )
    fig4.update_layout(height=350, template="plotly_white", showlegend=False)
    st.plotly_chart(fig4, use_container_width=True)
elif not ok_site.empty:
    st.info(f"Время отклика: **{ok_site.iloc[0]['response_time_ms']} мс**. Запустите больше замеров для графика.")
else:
    st.warning("Нет успешных ответов для этого URL.")
