import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium
from io import BytesIO
from datetime import datetime, timedelta

# ── Page Config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Hyperscaler Data Center Tracker",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=JetBrains+Mono:wght@400;500&display=swap');
    .stApp { font-family: 'DM Sans', sans-serif; }
    .main-header {
        font-size: 2.2rem; font-weight: 700; margin-bottom: 0.2rem;
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    }
    .sub-header { font-size: 1.05rem; color: #6b7280; margin-bottom: 1.5rem; font-weight: 400; }
    .metric-card {
        background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
        border: 1px solid #e2e8f0; border-radius: 12px;
        padding: 1.2rem 1.5rem; text-align: center;
    }
    .metric-value {
        font-size: 2rem; font-weight: 700; color: #0f172a;
        font-family: 'JetBrains Mono', monospace;
    }
    .metric-label { font-size: 0.8rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.05em; }
    div[data-testid="stSidebar"] { background: #f8fafc; }
    div[data-testid="stSidebar"] .stMarkdown h1 { font-size: 1.1rem; }
    .stale-warn { background: #fef3c7; border: 1px solid #f59e0b; border-radius: 8px; padding: 8px 12px; font-size: 0.85rem; color: #92400e; }
    .stale-ok { background: #ecfdf5; border: 1px solid #10b981; border-radius: 8px; padding: 8px 12px; font-size: 0.85rem; color: #065f46; }
    .opp-significant { color: #dc2626; font-weight: 700; }
    .opp-moderate { color: #ea580c; font-weight: 600; }
    .opp-low { color: #65a30d; }
    .confidence-high { color: #059669; font-weight: 600; }
    .confidence-medium { color: #d97706; }
    .confidence-low { color: #dc2626; }
    .section-label { font-size: 0.75rem; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 4px; }
</style>
""", unsafe_allow_html=True)

# ── Password Gate ────────────────────────────────────────────────────────────
def check_password():
    """Simple password protection for shared deployments."""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if st.session_state.authenticated:
        return True
    st.markdown('<div class="main-header">🏗️ Hyperscaler Data Center Tracker</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Enter password to continue</div>', unsafe_allow_html=True)
    pwd = st.text_input("Password", type="password", key="pwd_input")
    if st.button("Login"):
        if pwd == "2026!":
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Incorrect password.")
    return False

if not check_password():
    st.stop()

# ── Color Palette ────────────────────────────────────────────────────────────
COMPANY_COLORS = {
    "Meta":              "#0668E1",
    "Amazon (AWS)":      "#FF9900",
    "Microsoft":         "#00A4EF",
    "Google":            "#34A853",
    "Oracle / Stargate": "#F80000",
    "xAI":               "#1D1D1F",
    "CoreWeave":         "#7B2FBE",
    "Lambda":            "#FF6B35",
}

STATUS_ICONS = {
    "Operational": "✅", "Under Construction": "🏗️",
    "Announced": "📢", "Planning": "📋", "Delayed": "⏸️", "Cancelled": "❌",
}

# ── Load Data ────────────────────────────────────────────────────────────────
@st.cache_data
def load_data():
    # Support both filenames for backward compatibility
    import os
    if os.path.exists("data_centers_v2.csv"):
        df = pd.read_csv("data_centers_v2.csv")
    elif os.path.exists("data_centers.csv"):
        df = pd.read_csv("data_centers.csv")
    else:
        st.error("No data file found. Place data_centers_v2.csv or data_centers.csv in the app directory.")
        return pd.DataFrame()

    num_cols = ['phase1_investment_B', 'total_estimated_investment_B', 'capacity_mw', 'acres', 'sq_ft', 'num_buildings']
    for c in num_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    # Derived fields
    df['investment_display'] = df['total_estimated_investment_B'].where(df['total_estimated_investment_B'] > 0, df['phase1_investment_B'])
    df['capacity_gw'] = df['capacity_mw'] / 1000
    # Staleness
    if 'last_updated' in df.columns:
        df['last_updated_dt'] = pd.to_datetime(df['last_updated'], errors='coerce')
        today = pd.Timestamp.now().normalize()
        df['days_since_update'] = (today - df['last_updated_dt']).dt.days
        df['is_stale'] = df['days_since_update'] > 90
    else:
        df['days_since_update'] = 0
        df['is_stale'] = False
    return df

df = load_data()

# ── Helper Functions ─────────────────────────────────────────────────────────
def safe_str(val):
    if pd.isna(val) or val == '' or val == 'nan':
        return ''
    return str(val)

def fmt_money(val):
    if val == 0: return '—'
    return f"${val:,.1f}B"

def fmt_mw(val):
    if val == 0: return '—'
    if val >= 1000: return f"{val/1000:.1f} GW"
    return f"{int(val)} MW"

# ── Header ───────────────────────────────────────────────────────────────────
st.markdown('<div class="main-header">🏗️ Hyperscaler Data Center Tracker</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">U.S. AI compute infrastructure — tracking investment, energy, municipal approvals, and community impact across 8 companies</div>', unsafe_allow_html=True)

# ── Sidebar Filters ──────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🔍 Filters")
    companies = st.multiselect("Companies", sorted(df["company"].unique()), default=sorted(df["company"].unique()))
    statuses = st.multiselect("Status", sorted(df["status"].unique()), default=sorted(df["status"].unique()))
    states = st.multiselect("States", sorted(df["state"].unique()), default=[], help="Leave blank for all states")

    inv_max = float(df["investment_display"].max())
    if inv_max > 0:
        inv_range = st.slider("Investment Range ($B)", 0.0, inv_max, (0.0, inv_max), step=0.5)
    else:
        inv_range = (0.0, 0.0)

    st.markdown("---")
    st.markdown("### ⚙️ Data Quality")
    show_stale_only = st.checkbox("Show stale projects only (90+ days)", value=False)

    if 'confidence' in df.columns:
        conf_options = [c for c in ['high', 'medium', 'low'] if c in df['confidence'].unique()]
        confidence_filter = st.multiselect("Confidence Level", conf_options, default=conf_options)
    else:
        confidence_filter = []

    st.markdown("---")
    st.markdown("### 📊 Data Management")
    st.markdown("Edit `data_centers_v2.csv` to add/update projects, then refresh.")

# ── Apply Filters ────────────────────────────────────────────────────────────
filtered = df[
    (df["company"].isin(companies)) &
    (df["status"].isin(statuses)) &
    (df["investment_display"] >= inv_range[0]) &
    (df["investment_display"] <= inv_range[1])
]
if states:
    filtered = filtered[filtered["state"].isin(states)]
if show_stale_only:
    filtered = filtered[filtered["is_stale"] == True]
if confidence_filter and 'confidence' in df.columns:
    filtered = filtered[filtered['confidence'].isin(confidence_filter)]

# ══════════════════════════════════════════════════════════════════════════════
# TABS
# ══════════════════════════════════════════════════════════════════════════════
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Overview & Map",
    "🏛️ Municipal & Approvals",
    "⚡ Energy & Infrastructure",
    "🔍 Project Deep Dive",
    "📥 Export",
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1: OVERVIEW & MAP
# ══════════════════════════════════════════════════════════════════════════════
with tab1:
    # KPI Metrics
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    with col1:
        st.markdown(f'<div class="metric-card"><div class="metric-value">{len(filtered)}</div><div class="metric-label">Total Projects</div></div>', unsafe_allow_html=True)
    with col2:
        total_p1 = filtered["phase1_investment_B"].sum()
        st.markdown(f'<div class="metric-card"><div class="metric-value">${total_p1:,.1f}B</div><div class="metric-label">Phase 1 Investment</div></div>', unsafe_allow_html=True)
    with col3:
        total_full = filtered["total_estimated_investment_B"].sum()
        st.markdown(f'<div class="metric-card"><div class="metric-value">${total_full:,.1f}B</div><div class="metric-label">Total Est. Investment</div></div>', unsafe_allow_html=True)
    with col4:
        total_gw = filtered["capacity_gw"].sum()
        st.markdown(f'<div class="metric-card"><div class="metric-value">{total_gw:,.1f} GW</div><div class="metric-label">Known Capacity</div></div>', unsafe_allow_html=True)
    with col5:
        uc = len(filtered[filtered["status"] == "Under Construction"])
        st.markdown(f'<div class="metric-card"><div class="metric-value">{uc}</div><div class="metric-label">Under Construction</div></div>', unsafe_allow_html=True)
    with col6:
        stale_count = filtered['is_stale'].sum()
        color = '#dc2626' if stale_count > 0 else '#059669'
        st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:{color}">{int(stale_count)}</div><div class="metric-label">Stale (90+ days)</div></div>', unsafe_allow_html=True)

    st.markdown("")

    # Map
    st.markdown("#### 🗺️ Geographic Distribution")
    m = folium.Map(location=[38.5, -96.0], zoom_start=5, tiles="CartoDB positron")

    for _, row in filtered.iterrows():
        color = COMPANY_COLORS.get(row["company"], "#888888")
        status_icon = STATUS_ICONS.get(row["status"], "❓")
        inv = row["investment_display"]
        radius = max(6, min(25, 6 + inv * 1.5))
        opacity_map = {"Operational": 0.5, "Under Construction": 0.85, "Announced": 0.7, "Planning": 0.55, "Delayed": 0.4}
        fill_opacity = opacity_map.get(row["status"], 0.6)

        # Enhanced popup
        p1_str = fmt_money(row['phase1_investment_B'])
        full_str = fmt_money(row['total_estimated_investment_B'])
        cap_str = fmt_mw(row['capacity_mw'])
        opp = safe_str(row.get('community_opposition', ''))
        opp_color = {'significant': '#dc2626', 'moderate': '#ea580c', 'low': '#65a30d'}.get(opp, '#666')

        popup_parts = [
            f'<div style="font-family:Segoe UI,sans-serif;width:300px;padding:4px;">',
            f'<div style="font-size:14px;font-weight:700;color:{color};margin-bottom:2px;">{row["company"]}</div>',
            f'<div style="font-size:13px;font-weight:600;margin-bottom:6px;">{row["project_name"]}</div>',
            f'<table style="font-size:12px;width:100%;border-collapse:collapse;">',
            f'<tr><td style="color:#666;padding:2px 8px 2px 0;width:120px;">📍 Location</td><td>{row["city"]}, {row["state"]}</td></tr>',
            f'<tr><td style="color:#666;padding:2px 8px 2px 0;">📊 Status</td><td>{status_icon} {row["status"]}</td></tr>',
            f'<tr><td style="color:#666;padding:2px 8px 2px 0;">💰 Phase 1</td><td>{p1_str}</td></tr>',
            f'<tr><td style="color:#666;padding:2px 8px 2px 0;">💰 Total Est.</td><td>{full_str}</td></tr>',
        ]
        if row['capacity_mw'] > 0:
            popup_parts.append(f'<tr><td style="color:#666;padding:2px 8px 2px 0;">⚡ Capacity</td><td>{cap_str}</td></tr>')
        if row.get('acres', 0) > 0:
            popup_parts.append(f'<tr><td style="color:#666;padding:2px 8px 2px 0;">📐 Acres</td><td>{int(row["acres"]):,}</td></tr>')
        ps = safe_str(row.get('power_source', ''))
        if ps:
            popup_parts.append(f'<tr><td style="color:#666;padding:2px 8px 2px 0;">🔌 Power</td><td>{ps}</td></tr>')
        if opp and opp != 'none':
            popup_parts.append(f'<tr><td style="color:#666;padding:2px 8px 2px 0;">🗣️ Opposition</td><td style="color:{opp_color};font-weight:600;">{opp.upper()}</td></tr>')
        popup_parts.append('</table>')
        notes = safe_str(row.get('notes', ''))
        if notes:
            popup_parts.append(f'<div style="font-size:11px;color:#888;margin-top:6px;line-height:1.4;">{notes[:250]}{"..." if len(notes) > 250 else ""}</div>')
        popup_parts.append('</div>')

        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=radius, color=color, fill=True, fill_color=color,
            fill_opacity=fill_opacity, weight=2,
            popup=folium.Popup("".join(popup_parts), max_width=340),
            tooltip=f"{row['company']} — {row['project_name']} ({row['status']})",
        ).add_to(m)

    # Legend
    legend_html = """<div style="position:fixed;bottom:30px;left:60px;z-index:1000;background:white;padding:12px 16px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,0.15);font-family:Segoe UI,sans-serif;font-size:12px;"><div style="font-weight:700;margin-bottom:6px;">Companies</div>"""
    for company, c in COMPANY_COLORS.items():
        legend_html += f'<div style="margin:3px 0;"><span style="display:inline-block;width:12px;height:12px;background:{c};border-radius:50%;margin-right:6px;vertical-align:middle;"></span>{company}</div>'
    legend_html += '<div style="font-weight:700;margin-top:8px;">Circle Size = Investment $</div></div>'
    m.get_root().html.add_child(folium.Element(legend_html))
    st_folium(m, width=None, height=550, use_container_width=True)

    # Company Breakdown
    st.markdown("#### 📊 Investment by Company")
    company_summary = (
        filtered.groupby("company").agg(
            projects=("project_name", "count"),
            phase1=("phase1_investment_B", "sum"),
            total_est=("total_estimated_investment_B", "sum"),
            total_capacity_gw=("capacity_gw", "sum"),
            states_count=("state", "nunique"),
        ).sort_values("total_est", ascending=False).reset_index()
    )
    for _, row in company_summary.iterrows():
        color = COMPANY_COLORS.get(row["company"], "#888")
        max_inv = company_summary["total_est"].max()
        bar_width = int((row["total_est"] / max_inv) * 100) if max_inv > 0 else 0
        st.markdown(f"""
        <div style="margin-bottom:12px;">
            <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:4px;">
                <span style="font-weight:600;font-size:0.95rem;">{row['company']}</span>
                <span style="font-family:'JetBrains Mono',monospace;font-size:0.85rem;">
                    P1: ${row['phase1']:,.1f}B · Total: ${row['total_est']:,.1f}B · {row['projects']} projects · {row['total_capacity_gw']:.1f} GW
                </span>
            </div>
            <div style="background:#f1f5f9;border-radius:6px;height:22px;overflow:hidden;">
                <div style="background:{color};width:{bar_width}%;height:100%;border-radius:6px;"></div>
            </div>
        </div>""", unsafe_allow_html=True)

    # Status Breakdown
    st.markdown("#### 📋 Project Status")
    status_list = ["Operational", "Under Construction", "Announced", "Planning", "Delayed"]
    active_statuses = [s for s in status_list if s in filtered['status'].values]
    if active_statuses:
        status_cols = st.columns(len(active_statuses))
        for i, status in enumerate(active_statuses):
            with status_cols[i]:
                count = len(filtered[filtered["status"] == status])
                inv = filtered[filtered["status"] == status]["total_estimated_investment_B"].sum()
                icon = STATUS_ICONS.get(status, "")
                st.markdown(f'<div class="metric-card"><div style="font-size:1.5rem;">{icon}</div><div class="metric-value">{count}</div><div class="metric-label">{status}</div><div style="font-size:0.85rem;color:#64748b;margin-top:4px;">${inv:,.1f}B</div></div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2: MUNICIPAL & APPROVALS
# ══════════════════════════════════════════════════════════════════════════════
with tab2:
    st.markdown("#### 🏛️ Municipal Approvals, Tax Incentives & Community Impact")
    st.markdown("Projects with meaningful municipal data — zoning, tax incentives, bond issuances, and community opposition.")

    # Filter to projects with municipal data
    muni_fields = ['tax_incentive_detail', 'bond_issuance', 'community_opposition', 'zoning_status', 'infrastructure_commitments']
    has_muni = filtered.copy()
    has_muni['has_muni_data'] = False
    for f in muni_fields:
        if f in has_muni.columns:
            has_muni['has_muni_data'] = has_muni['has_muni_data'] | (has_muni[f].notna() & (has_muni[f] != '') & (has_muni[f] != 'none'))
    muni_df = has_muni[has_muni['has_muni_data']]

    if len(muni_df) == 0:
        st.info("No projects with municipal data in the current filter. Adjust filters or enrich the dataset.")
    else:
        # Opposition summary
        st.markdown("##### 🗣️ Community Opposition Overview")
        opp_col1, opp_col2, opp_col3, opp_col4 = st.columns(4)
        for col, level, emoji in [(opp_col1, 'significant', '🔴'), (opp_col2, 'moderate', '🟠'), (opp_col3, 'low', '🟢'), (opp_col4, 'none', '⚪')]:
            with col:
                count = len(muni_df[muni_df.get('community_opposition', '') == level]) if 'community_opposition' in muni_df.columns else 0
                st.markdown(f'<div class="metric-card"><div class="metric-value">{count}</div><div class="metric-label">{emoji} {level.upper()}</div></div>', unsafe_allow_html=True)

        st.markdown("")

        # Project-by-project municipal detail
        for _, row in muni_df.sort_values('total_estimated_investment_B', ascending=False).iterrows():
            color = COMPANY_COLORS.get(row['company'], '#888')
            opp = safe_str(row.get('community_opposition', ''))
            opp_class = {'significant': 'opp-significant', 'moderate': 'opp-moderate', 'low': 'opp-low'}.get(opp, '')

            with st.expander(f"**{row['company']}** — {row['project_name']} ({row['city']}, {row['state']}) · {STATUS_ICONS.get(row['status'], '')} {row['status']}"):
                c1, c2 = st.columns(2)
                with c1:
                    st.markdown("**Zoning & Approvals**")
                    zs = safe_str(row.get('zoning_status', ''))
                    zvd = safe_str(row.get('zoning_vote_date', ''))
                    if zs: st.markdown(f"- Zoning Status: **{zs.upper()}**" + (f" (voted {zvd})" if zvd else ""))

                    st.markdown("**Tax Incentives**")
                    ti = safe_str(row.get('tax_incentive_type', ''))
                    td = safe_str(row.get('tax_incentive_detail', ''))
                    if ti: st.markdown(f"- Type: {ti}")
                    if td: st.markdown(f"- Detail: {td}")

                    bi = safe_str(row.get('bond_issuance', ''))
                    if bi:
                        st.markdown("**Bond Issuance**")
                        st.markdown(f"- {bi}")

                with c2:
                    st.markdown("**Community Opposition**")
                    if opp and opp != 'none':
                        st.markdown(f'<span class="{opp_class}">{opp.upper()}</span>', unsafe_allow_html=True)
                    else:
                        st.markdown("None reported")

                    ic = safe_str(row.get('infrastructure_commitments', ''))
                    if ic:
                        st.markdown("**Infrastructure Commitments**")
                        st.markdown(f"- {ic}")

                    src = safe_str(row.get('source_url', ''))
                    if src:
                        st.markdown(f"**Source:** [{src[:60]}...]({src})")

                notes = safe_str(row.get('notes', ''))
                if notes:
                    st.markdown(f"**Notes:** {notes}")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3: ENERGY & INFRASTRUCTURE
# ══════════════════════════════════════════════════════════════════════════════
with tab3:
    st.markdown("#### ⚡ Energy Sourcing & Power Infrastructure")

    # Filter to projects with energy data
    energy_fields = ['power_source', 'utility_partner', 'power_plant_construction', 'renewable_commitment']
    has_energy = filtered.copy()
    has_energy['has_energy_data'] = False
    for f in energy_fields:
        if f in has_energy.columns:
            has_energy['has_energy_data'] = has_energy['has_energy_data'] | (has_energy[f].notna() & (has_energy[f] != ''))
    energy_df = has_energy[has_energy['has_energy_data']]

    if len(energy_df) == 0:
        st.info("No projects with energy data in the current filter.")
    else:
        # Power source summary
        st.markdown("##### 🔌 Power Source Mix")
        if 'power_source' in energy_df.columns:
            ps_counts = energy_df[energy_df['power_source'] != '']['power_source'].value_counts()
            ps_cols = st.columns(min(len(ps_counts), 6))
            for i, (ps, count) in enumerate(ps_counts.items()):
                if i < 6:
                    with ps_cols[i]:
                        emoji = {'grid': '🔌', 'natural_gas_onsite': '🔥', 'nuclear_ppa': '☢️', 'renewable': '🌿', 'microgrid': '⚡', 'mixed': '🔄', 'colo_grid': '🏢'}.get(ps, '❓')
                        st.markdown(f'<div class="metric-card"><div class="metric-value">{count}</div><div class="metric-label">{emoji} {ps.replace("_", " ").title()}</div></div>', unsafe_allow_html=True)

        # Total capacity by power source
        st.markdown("##### 📊 Capacity by Power Source")
        if 'power_source' in energy_df.columns:
            cap_by_source = energy_df[energy_df['capacity_mw'] > 0].groupby('power_source')['capacity_mw'].sum().sort_values(ascending=False)
            for ps, mw in cap_by_source.items():
                bar_pct = int(mw / cap_by_source.max() * 100) if cap_by_source.max() > 0 else 0
                st.markdown(f"""<div style="margin-bottom:8px;">
                    <div style="display:flex;justify-content:space-between;margin-bottom:2px;">
                        <span style="font-weight:600;">{ps.replace('_',' ').title()}</span>
                        <span style="font-family:'JetBrains Mono',monospace;">{fmt_mw(mw)}</span>
                    </div>
                    <div style="background:#f1f5f9;border-radius:4px;height:16px;overflow:hidden;">
                        <div style="background:#f59e0b;width:{bar_pct}%;height:100%;border-radius:4px;"></div>
                    </div>
                </div>""", unsafe_allow_html=True)

        st.markdown("")

        # Utility partner summary
        st.markdown("##### 🏢 Utility Partners")
        if 'utility_partner' in energy_df.columns:
            util_df = energy_df[energy_df['utility_partner'] != ''][['company', 'project_name', 'city', 'state', 'utility_partner', 'capacity_mw', 'utility_filing_status']].copy()
            if len(util_df) > 0:
                util_df['capacity_mw'] = util_df['capacity_mw'].apply(lambda x: fmt_mw(x))
                st.dataframe(
                    util_df.rename(columns={
                        'company': 'Company', 'project_name': 'Project', 'city': 'City', 'state': 'State',
                        'utility_partner': 'Utility Partner', 'capacity_mw': 'Capacity', 'utility_filing_status': 'Filing Status'
                    }), use_container_width=True, hide_index=True,
                )

        st.markdown("")

        # Dedicated power plant construction
        st.markdown("##### 🏭 Dedicated Power Plant Construction")
        if 'power_plant_construction' in energy_df.columns:
            ppc = energy_df[energy_df['power_plant_construction'] != ''][['company', 'project_name', 'state', 'power_plant_construction']]
            if len(ppc) > 0:
                for _, row in ppc.iterrows():
                    st.markdown(f"**{row['company']}** — {row['project_name']} ({row['state']})")
                    st.markdown(f"> {row['power_plant_construction']}")
                    st.markdown("")
            else:
                st.info("No dedicated power plant construction data yet.")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 4: PROJECT DEEP DIVE
# ══════════════════════════════════════════════════════════════════════════════
with tab4:
    st.markdown("#### 🔍 Project Deep Dive")

    # Staleness alerts
    stale_projects = filtered[filtered['is_stale'] == True]
    if len(stale_projects) > 0:
        st.markdown(f'<div class="stale-warn">⚠️ <strong>{len(stale_projects)} projects</strong> have not been updated in 90+ days and may need review.</div>', unsafe_allow_html=True)
        with st.expander(f"View {len(stale_projects)} stale projects"):
            for _, row in stale_projects.sort_values('days_since_update', ascending=False).iterrows():
                days = int(row['days_since_update'])
                st.markdown(f"- **{row['company']}** — {row['project_name']} ({row['state']}) · Last updated: {safe_str(row.get('last_updated',''))} ({days} days ago)")
    else:
        st.markdown('<div class="stale-ok">✅ All projects updated within 90 days.</div>', unsafe_allow_html=True)

    st.markdown("")

    # Confidence breakdown
    st.markdown("##### 📊 Data Confidence Distribution")
    if 'confidence' in filtered.columns:
        conf_counts = filtered['confidence'].value_counts()
        conf_cols = st.columns(3)
        for i, (level, emoji) in enumerate([('high', '🟢'), ('medium', '🟡'), ('low', '🔴')]):
            with conf_cols[i]:
                count = conf_counts.get(level, 0)
                st.markdown(f'<div class="metric-card"><div class="metric-value">{count}</div><div class="metric-label">{emoji} {level.upper()}</div></div>', unsafe_allow_html=True)

    st.markdown("")

    # Searchable project selector
    st.markdown("##### 🔎 Project Lookup")
    project_names = filtered['project_name'].sort_values().tolist()
    selected_project = st.selectbox("Select a project", [''] + project_names)

    if selected_project:
        proj = filtered[filtered['project_name'] == selected_project].iloc[0]
        color = COMPANY_COLORS.get(proj['company'], '#888')

        st.markdown(f"---")
        st.markdown(f"### <span style='color:{color}'>{proj['company']}</span> — {proj['project_name']}", unsafe_allow_html=True)

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("**📍 Location**")
            st.markdown(f"{proj['city']}, {safe_str(proj.get('county',''))}, {proj['state']}")
            if proj.get('acres', 0) > 0: st.markdown(f"📐 {int(proj['acres']):,} acres")
            if proj.get('sq_ft', 0) > 0: st.markdown(f"🏢 {int(proj['sq_ft']):,} sq ft")
            if proj.get('num_buildings', 0) > 0: st.markdown(f"🏗️ {int(proj['num_buildings'])} buildings")
        with c2:
            st.markdown("**💰 Financials**")
            st.markdown(f"Phase 1: {fmt_money(proj['phase1_investment_B'])}")
            st.markdown(f"Total Est: {fmt_money(proj['total_estimated_investment_B'])}")
            inv_src = safe_str(proj.get('investment_source', ''))
            if inv_src: st.markdown(f"Source: {inv_src}")
        with c3:
            st.markdown("**📊 Status & Timeline**")
            st.markdown(f"{STATUS_ICONS.get(proj['status'], '')} **{proj['status']}**")
            for field, label in [('date_announced', 'Announced'), ('groundbreaking_date', 'Groundbreaking'), ('phase1_completion', 'Phase 1 Target'), ('full_buildout_target', 'Full Buildout')]:
                v = safe_str(proj.get(field, ''))
                if v: st.markdown(f"{label}: {v}")

        c4, c5 = st.columns(2)
        with c4:
            st.markdown("**⚡ Energy & Power**")
            for field, label in [('capacity_mw', 'Capacity'), ('power_source', 'Power Source'), ('utility_partner', 'Utility'), ('utility_filing_status', 'Filing Status'), ('renewable_commitment', 'Renewable'), ('cooling_type', 'Cooling'), ('chip_platform', 'Compute')]:
                v = safe_str(proj.get(field, ''))
                if v and v != '0' and v != '0.0':
                    if field == 'capacity_mw':
                        v = fmt_mw(proj['capacity_mw'])
                    st.markdown(f"- {label}: {v}")
            ppc = safe_str(proj.get('power_plant_construction', ''))
            if ppc: st.markdown(f"- Power Plant: {ppc}")

        with c5:
            st.markdown("**🏛️ Municipal**")
            for field, label in [('zoning_status', 'Zoning'), ('tax_incentive_type', 'Tax Incentive Type'), ('tax_incentive_detail', 'Tax Detail'), ('community_opposition', 'Opposition'), ('bond_issuance', 'Bonds'), ('infrastructure_commitments', 'Infrastructure')]:
                v = safe_str(proj.get(field, ''))
                if v and v != 'none':
                    st.markdown(f"- {label}: {v}")

        notes = safe_str(proj.get('notes', ''))
        if notes:
            st.markdown("**📝 Notes**")
            st.info(notes)

        src = safe_str(proj.get('source_url', ''))
        if src:
            st.markdown(f"**🔗 Source:** [{src[:80]}...]({src})")

        conf = safe_str(proj.get('confidence', ''))
        lu = safe_str(proj.get('last_updated', ''))
        days = int(proj.get('days_since_update', 0))
        meta_parts = []
        if conf: meta_parts.append(f"Confidence: **{conf}**")
        if lu: meta_parts.append(f"Last Updated: **{lu}** ({days} days ago)")
        if meta_parts:
            st.markdown(f"*{' · '.join(meta_parts)}*")

        # Status flags and change log
        flags = safe_str(proj.get('status_flags', ''))
        changelog = safe_str(proj.get('status_change_log', ''))
        if flags:
            flag_badges = " ".join([f"`{f.strip()}`" for f in flags.split(";")])
            st.markdown(f"**🏷️ Status Flags:** {flag_badges}")
        if changelog:
            with st.expander("📜 Status Change Log"):
                for entry in changelog.split(". "):
                    entry = entry.strip()
                    if entry:
                        st.markdown(f"- {entry}.")

    st.markdown("")

    # Full Database Table
    st.markdown("##### 📄 Full Project Database")
    display_cols = ['company', 'project_name', 'city', 'state', 'status', 'status_flags',
                    'phase1_investment_B', 'total_estimated_investment_B', 'capacity_mw',
                    'power_source', 'community_opposition', 'confidence', 'last_updated', 'notes']
    available_cols = [c for c in display_cols if c in filtered.columns]
    display_df = filtered[available_cols].sort_values(['company', 'total_estimated_investment_B'], ascending=[True, False])
    col_rename = {
        'company': 'Company', 'project_name': 'Project', 'city': 'City', 'state': 'State',
        'status': 'Status', 'status_flags': 'Flags', 'phase1_investment_B': 'Phase 1 ($B)', 'total_estimated_investment_B': 'Total ($B)',
        'capacity_mw': 'MW', 'power_source': 'Power', 'community_opposition': 'Opposition',
        'confidence': 'Conf.', 'last_updated': 'Updated', 'notes': 'Notes',
    }
    st.dataframe(display_df.rename(columns=col_rename), use_container_width=True, hide_index=True, height=500)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 5: EXPORT
# ══════════════════════════════════════════════════════════════════════════════
with tab5:
    st.markdown("#### 📥 Export Data")

    # State Summary
    state_summary = (
        filtered.groupby("state").agg(
            projects=("project_name", "count"),
            phase1=("phase1_investment_B", "sum"),
            total_est=("total_estimated_investment_B", "sum"),
            capacity_mw=("capacity_mw", "sum"),
            companies=("company", lambda x: ", ".join(sorted(x.unique()))),
        ).sort_values("total_est", ascending=False).reset_index()
    )

    st.markdown("##### 🗺️ Investment by State")
    st.dataframe(
        state_summary.rename(columns={
            'state': 'State', 'projects': '# Projects', 'phase1': 'Phase 1 ($B)',
            'total_est': 'Total Est ($B)', 'capacity_mw': 'Total MW', 'companies': 'Companies',
        }), use_container_width=True, hide_index=True,
    )

    st.markdown("")

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        csv_data = filtered.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Download Filtered CSV", csv_data, "hyperscaler_data_centers_filtered.csv", "text/csv")
    with col_b:
        buffer = BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            filtered.to_excel(writer, index=False, sheet_name="Data Centers")
            company_summary = filtered.groupby("company").agg(
                projects=("project_name", "count"), phase1=("phase1_investment_B", "sum"),
                total_est=("total_estimated_investment_B", "sum"), capacity_gw=("capacity_gw", "sum"),
            ).sort_values("total_est", ascending=False).reset_index()
            company_summary.to_excel(writer, index=False, sheet_name="Company Summary")
            state_summary.to_excel(writer, index=False, sheet_name="State Summary")

            # Municipal sheet
            muni_cols = ['company', 'project_name', 'city', 'state', 'status', 'zoning_status', 'zoning_vote_date',
                         'tax_incentive_type', 'tax_incentive_detail', 'community_opposition', 'bond_issuance', 'infrastructure_commitments']
            avail_muni = [c for c in muni_cols if c in filtered.columns]
            filtered[avail_muni].to_excel(writer, index=False, sheet_name="Municipal Details")

            # Energy sheet
            energy_cols = ['company', 'project_name', 'city', 'state', 'capacity_mw', 'power_source',
                           'utility_partner', 'utility_filing_status', 'renewable_commitment', 'power_plant_construction', 'cooling_type']
            avail_energy = [c for c in energy_cols if c in filtered.columns]
            filtered[avail_energy].to_excel(writer, index=False, sheet_name="Energy & Power")

        st.download_button("⬇️ Download Filtered Excel", buffer.getvalue(), "hyperscaler_data_centers_filtered.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    with col_c:
        full_csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Download Full Dataset (CSV)", full_csv, "hyperscaler_data_centers_full.csv", "text/csv")


# ── Footer ───────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("""
<div style="text-align:center;color:#94a3b8;font-size:0.8rem;padding:1rem 0;">
    <strong>Hyperscaler Data Center Tracker v2.1</strong> — 8 AI compute companies: Meta, AWS, Microsoft, Google, Oracle/Stargate, xAI, CoreWeave, Lambda.<br>
    66 projects across 26 states · 40-column schema with status flags and change logs · Last data refresh: March 6, 2026.<br>
    Sources: SEC filings, press releases, municipal records, trade press (DCD, DCF, CNBC, Bloomberg) · Not investment advice.<br>
    Edit <code>data_centers_v2.csv</code> to add/update projects · <a href="https://emma.msrb.org" target="_blank">EMMA</a> · <a href="https://www.sec.gov/cgi-bin/browse-edgar" target="_blank">EDGAR</a>
</div>
""", unsafe_allow_html=True)
