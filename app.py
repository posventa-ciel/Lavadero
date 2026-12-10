import streamlit as st
import pandas as pd
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime, date, timedelta
import json
import pytz
import plotly.express as px
import plotly.graph_objects as go

# --- 1. CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(
    page_title="Gestión Integral Lavadero y Taller", 
    layout="wide",
    page_icon="logo.png"
)

# --- 2. ESTILOS CSS ---
st.markdown("""
<style>
    .block-container { padding-top: 1.5rem !important; padding-bottom: 1rem !important; }
    .header-box {
        background: linear-gradient(90deg, #00235d 0%, #001538 100%);
        padding: 15px 20px; border-radius: 8px; color: white;
        display: flex; justify-content: space-between; align-items: center;
        margin-bottom: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    .header-title { font-size: 24px; font-weight: bold; text-transform: uppercase; margin: 0; }
    .compact-row { border-bottom: 1px solid #e0e0e0; padding: 2px 0 !important; margin: 0 !important; line-height: 1.2 !important; }
    p { margin: 0 !important; }
    .txt-patente { color: #00235d; font-weight: 700; font-size: 13px; }
    .txt-truncado { color: #333; font-weight: 500; font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block; width: 100%; }
    .txt-asesor { color: #666; font-style: italic; font-size: 11px; }
    .badge { padding: 3px 6px; border-radius: 4px; font-weight: bold; font-size: 11px; text-align: center; min-width: 70px; display: inline-block; line-height: 1.1; }
    .badge-red { background-color: #d32f2f; color: white; }
    .badge-yellow { background-color: #fbc02d; color: black; }
    .badge-ok { background-color: #2e7d32; color: white; }
    .badge-blue { background-color: #00235d; color: white; }
    .badge-gray { background-color: #6c757d; color: white; } 
    .badge-teal { background-color: #17a2b8; color: white; }
    .stButton button { height: 24px !important; min-height: 24px !important; font-size: 11px !important; padding: 0 8px !important; margin: 1px 0 !important; }
    div[data-testid="stVerticalBlock"] > div { gap: 0rem !important; }
    div[data-testid="column"] { padding: 0 !important; }
</style>
""", unsafe_allow_html=True)

# --- 3. CONEXIÓN ---
def conectar_sheet():
    try:
        scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
        key_dict = json.loads(st.secrets["service_account"])
        creds = ServiceAccountCredentials.from_json_keyfile_dict(key_dict, scope)
        client = gspread.authorize(creds)
        url = "https://docs.google.com/spreadsheets/d/1zw3qrKmdK_gmGL8k_nDyC2ugWb_hMINDxNvqzE2Japo/edit"
        return client.open_by_url(url).worksheet("PLAN GENERAL")
    except Exception as e:
        st.error(f"Error conectando: {e}"); return None
        
def conectar_sheet_gastos():
    try:
        scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
        key_dict = json.loads(st.secrets["service_account"])
        creds = ServiceAccountCredentials.from_json_keyfile_dict(key_dict, scope)
        client = gspread.authorize(creds)
        url = "https://docs.google.com/spreadsheets/d/1zw3qrKmdK_gmGL8k_nDyC2ugWb_hMINDxNvqzE2Japo/edit"
        return client.open_by_url(url).worksheet("GASTOS_LAVADERO")
    except Exception as e:
        st.error(f"Error conectando gastos: {e}"); return None

def conectar_sheet_asesores():
    try:
        scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
        key_dict = json.loads(st.secrets["service_account"])
        creds = ServiceAccountCredentials.from_json_keyfile_dict(key_dict, scope)
        client = gspread.authorize(creds)
        url = "https://docs.google.com/spreadsheets/d/1zw3qrKmdK_gmGL8k_nDyC2ugWb_hMINDxNvqzE2Japo/edit"
        return client.open_by_url(url).worksheet("ASESORES")
    except Exception as e:
        st.error(f"Error conectando pestaña ASESORES: {e}")
        return None

# --- 4. FUNCIONES AUXILIARES ---
def procesar_fecha_flexible(val, hoy, tz, fecha_base=None):
    val = str(val).strip().replace("-", "/")
    if not val: return tz.localize(datetime(2099, 12, 31))
    
    if ":" in val and len(val) <= 5:
        try:
            h, m = map(int, val.split(':'))
            base = fecha_base if fecha_base else hoy 
            return tz.localize(datetime(base.year, base.month, base.day, h, m))
        except: pass
        
    formatos = ["%d/%m/%Y %H:%M", "%d/%m/%y %H:%M", "%d/%m %H:%M", "%d/%m/%Y", "%d/%m"]
    for fmt in formatos:
        try:
            dt = datetime.strptime(val, fmt)
            if "Y" not in fmt and "y" not in fmt: dt = dt.replace(year=hoy.year)
            return tz.localize(dt)
        except ValueError: continue
    return tz.localize(datetime(2099, 12, 31))

def formatear_fecha_corta(dt, now_dt):
    if dt.year == 2099: return "S/D"
    if dt.date() == now_dt.date(): return dt.strftime("%H:%M")
    return dt.strftime("%d/%m %H:%M")

def generar_badge_alertas(prometido_dt, now_dt, estado_actual):
    texto = formatear_fecha_corta(prometido_dt, now_dt)
    if estado_actual == "PAUSA": return f"<div class='badge badge-gray'>{texto}<br>PAUSADO</div>"
    if estado_actual == "REPASO": return f"<div class='badge badge-teal'>{texto}<br>REPASO</div>"
    if prometido_dt.year == 2099: return f"<div class='badge badge-gray'>{texto}</div>"
    
    es_hoy = prometido_dt.date() <= now_dt.date()
    diff = (prometido_dt - now_dt).total_seconds() / 60
    
    if diff < 0: return f"<div class='badge badge-red'>{texto}<br>DEMORADO</div>"
    if not es_hoy: return f"<div class='badge badge-blue'>{texto}<br>PRÓXIMO</div>"
    
    if diff <= 30: return f"<div class='badge badge-red'>{texto}<br>YA!</div>"
    elif diff <= 60: return f"<div class='badge badge-yellow'>{texto}<br>ATENCIÓN</div>"
    return f"<b>{texto}</b>"

def limpiar_asesor(nombre):
    if not nombre: return ""
    partes = nombre.split()
    return partes[1] if len(partes) > 1 and partes[0].isdigit() else partes[0]

def calcular_tiempo_neto(item):
    try:
        fmt = "%H:%M"
        t1 = (datetime.strptime(item['fin'], fmt) - datetime.strptime(item['ini'], fmt)).total_seconds() / 60 if item['ini'] and item['fin'] else 0
        t2 = (datetime.strptime(item['fin2'], fmt) - datetime.strptime(item['ini2'], fmt)).total_seconds() / 60 if item['ini2'] and item['fin2'] else 0
        return max(0, int(t1 + t2))
    except: return 0

# --- 5. MAIN ---
def main():
    tz_ar = pytz.timezone('America/Argentina/Buenos_Aires')
    now_dt = datetime.now(tz_ar)
    hora_actual = now_dt.strftime("%H:%M")
    hoy_date = now_dt.date()
    hoy_str = hoy_date.strftime("%d/%m/%Y")

    st.markdown(f'<div class="header-box"><div class="header-title">CONTROL INTEGRAL POSVENTA</div><div style="text-align: right;"><b>{hoy_str}</b><br>{hora_actual} hs</div></div>', unsafe_allow_html=True)

    hoja = conectar_sheet()
    if not hoja: return
    raw_data = hoja.get_all_values()

    IDX_FECHA, IDX_ING_DMS, IDX_ASE, IDX_DOM, IDX_MOD, IDX_CLI, IDX_TRABAJO, IDX_PRO = 0, 1, 2, 3, 4, 5, 6, 7
    IDX_INI1, IDX_FIN1, IDX_INI2, IDX_FIN2, IDX_EST, IDX_CTRL, IDX_FECHA_FIN, IDX_RECUPERO = 8, 9, 10, 11, 12, 13, 14, 15

    with st.sidebar:
        try: st.image("logo.png", use_container_width=True)
        except: st.warning("Sube logo.png a GitHub")
            
        st.markdown("### 🔍 Buscar Patente")
        busqueda = st.text_input("", placeholder="Ej: AB123CD", label_visibility="collapsed").upper()
        st.markdown("---")
        fecha_sel = st.date_input("Ver fecha:", hoy_date)
        f_str, f_str_cero = fecha_sel.strftime("%-d/%-m/%Y"), fecha_sel.strftime("%d/%m/%Y")

    pendientes, finalizados_ver, turnos_eficiencia = [], [], []
    historial_global = [] 
    historial_taller = [] 

    for i, fila in enumerate(raw_data[1:], start=2):
        if len(fila) < 16: fila += [""] * (16 - len(fila))
        
        f_ingreso_raw = fila[IDX_FECHA].strip()
        hora_recep_raw = fila[IDX_ING_DMS].strip()

        # --- FILTRO MAESTRO ---
        if not f_ingreso_raw and not hora_recep_raw: continue

        dom_raw = fila[IDX_DOM].upper().strip()
        display_dom = dom_raw if dom_raw else "S/D"
        
        if busqueda and busqueda not in display_dom: continue

        pro_raw = fila[IDX_PRO].upper().strip()
        estado = fila[IDX_EST].strip().upper()
        f_fin_celda = fila[IDX_FECHA_FIN].strip()
        es_de_fecha = (f_str in f_ingreso_raw) or (f_str_cero in f_ingreso_raw)
        tiene_fin = fila[IDX_FIN1].strip() != "" or fila[IDX_FIN2].strip() != ""
        
        # Fecha Base Ingreso
        f_dt_ingreso = None
        try:
            f_dt_ingreso = datetime.strptime(f_ingreso_raw.split()[0], "%d/%m/%Y")
        except: 
            try: f_dt_ingreso = datetime.strptime(f_ingreso_raw, "%d/%m/%Y")
            except: pass
        
        try:
            h_ing = f_ingreso_raw.split()[1] if len(f_ingreso_raw.split()) > 1 else ""
            f_ing_display = f"{f_dt_ingreso.strftime('%d/%m')} {h_ing}" if f_dt_ingreso else f_ingreso_raw
        except: f_ing_display = f_ingreso_raw

        dt_prometido = procesar_fecha_flexible(fila[IDX_PRO], hoy_date, tz_ar, fecha_base=f_dt_ingreso)

        item = {
            "fila": i, "dom": display_dom, "mod": fila[IDX_MOD], "cli": fila[IDX_CLI], "ase": limpiar_asesor(fila[IDX_ASE]),
            "pro_dt": dt_prometido, "pro_str": fila[IDX_PRO], "ingreso": f_ing_display,
            "ini": fila[IDX_INI1], "fin": fila[IDX_FIN1],
            "ini2": fila[IDX_INI2], "fin2": fila[IDX_FIN2], 
            "est": estado, "ok": fila[IDX_CTRL].strip().upper() in ["SI", "OK"], 
            "f_fin_real": f_fin_celda, "trabajo": fila[IDX_TRABAJO].upper()
        }

        # --- 1. LAVADERO ---
        no_se_lava = any(x in pro_raw for x in ["NO SE LAVA", "NO VINO", "SIN TURNO"])
        if not no_se_lava and f_ingreso_raw:
            if not tiene_fin or estado in ["PAUSA", "REPASO"]:
                pendientes.append(item)
            else:
                if es_de_fecha or (fecha_sel == hoy_date and f_fin_celda == hoy_str):
                    finalizados_ver.append(item)
                
                # --- CAMBIO IMPORTANTE HISTORIAL: Usar Fecha FIN, no Inicio ---
                if f_fin_celda: # Solo si tiene fecha de finalización
                    try:
                        f_fin_dt = datetime.strptime(f_fin_celda, "%d/%m/%Y")
                        t_n = calcular_tiempo_neto(item)
                        if t_n > 0: 
                            historial_global.append({
                                "Fecha": f_fin_dt, 
                                "Mes": f_fin_dt.strftime("%Y-%m"), 
                                "Mins": t_n,
                                "Patente": display_dom,
                                "Asesor": item['ase']
                            })
                    except: pass

        # --- 2. TALLER ---
        if hora_recep_raw:
            vino_real = "NO VINO" not in pro_raw
            es_dms = (hora_recep_raw != "13:00")
            txt_t = item['trabajo']
            palabras_serv = ["SERV", "KM", "MANT", "10K", "20K", "30K", "40K", "50K", "60K", "70K", "80K", "90K", "100K"]
            es_servicio = any(x in txt_t for x in palabras_serv)
            es_recuperado = (fila[IDX_RECUPERO].upper() == "SI")
            
            if es_de_fecha:
                turnos_eficiencia.append({
                    "fila": i, "dom": display_dom, "cli": fila[IDX_CLI], "mod": fila[IDX_MOD], 
                    "ase": item['ase'], "dms": es_dms, "vino": vino_real, 
                    "serv": es_servicio, "rec": es_recuperado
                })

            if f_dt_ingreso:
                historial_taller.append({
                    "Mes": f_dt_ingreso.strftime("%Y-%m"),
                    "DMS": es_dms, "Vino": vino_real, "Serv": es_servicio, "Rec": es_recuperado
                })

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "🧽 Lavadero",
        "📊 Métricas Hoy",
        "📅 Historial",
        "📈 Eficiencia Turnos",
        "💰 Costos e Insumos",
        "👨‍🔧 Seguimiento Asesores"
    ])

    with tab1:
        st.subheader(f"Pendientes ({len(pendientes)})")
        if pendientes:
            pendientes.sort(key=lambda x: x["pro_dt"])
            cols_p = [0.8, 1.0, 0.8, 1.4, 1.4, 0.8, 1.2]
            h_p = st.columns(cols_p); h_p[0].caption("HS. ENTREGA"); h_p[1].caption("INGRESO"); h_p[2].caption("DOMINIO"); h_p[3].caption("CLIENTE"); h_p[4].caption("MODELO"); h_p[5].caption("ASESOR"); h_p[6].caption("ACCIONES")
            for p in pendientes:
                with st.container():
                    c = st.columns(cols_p)
                    c[0].markdown(generar_badge_alertas(p['pro_dt'], now_dt, p['est']), unsafe_allow_html=True)
                    c[1].write(f"<small>{p['ingreso']}</small>", unsafe_allow_html=True)
                    c[2].write(f"**{p['dom']}**")
                    c[3].markdown(f"<span class='txt-truncado'>{p['cli']}</span>", unsafe_allow_html=True)
                    c[4].markdown(f"<span class='txt-truncado'>{p['mod']}</span>", unsafe_allow_html=True)
                    c[5].write(p['ase'])
                    with c[6]:
                        if not p['ini']:
                            if st.button("▶️", key=f"s{p['fila']}", type="primary"):
                                hoja.update_cell(p['fila'], IDX_INI1+1, now_dt.strftime("%H:%M")); hoja.update_cell(p['fila'], IDX_EST+1, "LAVANDO"); st.rerun()
                        elif not (p['fin'] or p['fin2']):
                            cb = st.columns(2)
                            if cb[0].button("⏸️", key=f"p{p['fila']}"):
                                hoja.update_cell(p['fila'], IDX_FIN1+1, now_dt.strftime("%H:%M")); hoja.update_cell(p['fila'], IDX_EST+1, "PAUSA"); st.rerun()
                            if cb[1].button("🏁", key=f"f{p['fila']}"):
                                hoja.update_cell(p['fila'], IDX_FIN1+1, now_dt.strftime("%H:%M")); hoja.update_cell(p['fila'], IDX_EST+1, "FINALIZADO"); hoja.update_cell(p['fila'], IDX_FECHA_FIN+1, hoy_str); st.rerun()
                        elif p['est'] == "PAUSA":
                            if st.button("🔄", key=f"r{p['fila']}"):
                                hoja.update_cell(p['fila'], IDX_INI2+1, now_dt.strftime("%H:%M")); hoja.update_cell(p['fila'], IDX_EST+1, "REPASO"); st.rerun()
                        elif p['est'] == "REPASO":
                            if st.button("🏁", key=f"f2{p['fila']}"):
                                hoja.update_cell(p['fila'], IDX_FIN2+1, now_dt.strftime("%H:%M")); hoja.update_cell(p['fila'], IDX_EST+1, "FINALIZADO"); hoja.update_cell(p['fila'], IDX_FECHA_FIN+1, hoy_str); st.rerun()
                st.markdown("<div class='compact-row'></div>", unsafe_allow_html=True)

        st.markdown("---")
        st.subheader(f"Finalizados ({len(finalizados_ver)})")
        if finalizados_ver:
            finalizados_ver.sort(key=lambda x: (x['ok'], x['pro_dt']))
            cols_f = [0.8, 1.0, 0.5, 0.5, 0.5, 0.8, 1.4, 0.7, 1.2]
            h_f = st.columns(cols_f); h_f[0].caption("HS. ENTREGA"); h_f[1].caption("INGRESO"); h_f[2].caption("INI"); h_f[3].caption("FIN"); h_f[4].caption("T."); h_f[5].caption("DOM"); h_f[6].caption("CLIENTE"); h_f[7].caption("ASESOR"); h_f[8].caption("CONTROL")
            for t in finalizados_ver:
                t['min_total'] = calcular_tiempo_neto(t)
                with st.container():
                    r = st.columns(cols_f)
                    r[0].write(f"<small>{t['pro_str']}</small>", unsafe_allow_html=True)
                    r[1].write(f"<small>{t['ingreso']}</small>", unsafe_allow_html=True)
                    r[2].write(t['ini']); r[3].write(t['fin2'] if t['fin2'] else t['fin']); r[4].write(f"{t['min_total']}'")
                    r[5].markdown(f"<b>{t['dom']}</b>", unsafe_allow_html=True)
                    r[6].markdown(f"<span class='txt-truncado'>{t['cli']}</span>", unsafe_allow_html=True)
                    r[7].write(t['ase'])
                    with r[8]:
                        c_chk, c_txt = st.columns([0.2, 0.8])
                        with c_chk:
                            nk = st.checkbox("", value=t['ok'], key=f"ck{t['fila']}", label_visibility="collapsed")
                            if nk != t['ok']: hoja.update_cell(t['fila'], IDX_CTRL+1, "SI" if nk else ""); st.rerun()
                        with c_txt:
                            if t['ok']: st.markdown("<span class='badge-ok'>CONTROLADO</span>", unsafe_allow_html=True)
                            else: st.markdown(generar_badge_alertas(t['pro_dt'], now_dt, "FINALIZADO"), unsafe_allow_html=True)
                st.markdown("<div class='compact-row'></div>", unsafe_allow_html=True)

    with tab2:
        st.subheader("Resumen de Hoy")
        if finalizados_ver:
            df_hoy = pd.DataFrame(finalizados_ver); df_hoy['minutos'] = df_hoy.apply(calcular_tiempo_neto, axis=1)
            c1, c2, c3 = st.columns(3); c1.metric("Lavados", len(df_hoy)); c2.metric("Promedio Real", f"{int(df_hoy['minutos'].mean())} min"); c3.metric("Máximo", f"{df_hoy['minutos'].max()} min")
            col_g1, col_g2 = st.columns(2)
            with col_g1: st.plotly_chart(px.bar(df_hoy, x='dom', y='minutos', color='minutos', title="Tiempo por Patente"), use_container_width=True)
            with col_g2: st.plotly_chart(px.pie(df_hoy, names='ase', title="Lavados por Asesor"), use_container_width=True)
        else: st.info("Sin datos de hoy.")

    with tab3:
        st.subheader("📅 Historial Mensual")
        meses_lav = [x['Mes'] for x in historial_global]
        meses_tal = [x['Mes'] for x in historial_taller]
        meses_disp = sorted(list(set(meses_lav + meses_tal)), reverse=True)

        if meses_disp:
            col_sel, _ = st.columns([1, 4])
            with col_sel: 
                m_sel = st.selectbox("Seleccionar Mes:", meses_disp)
            
            # --- SECCIÓN LAVADERO ---
            df_h_lav = pd.DataFrame(historial_global)
            if not df_h_lav.empty:
                df_mes_actual = df_h_lav[df_h_lav['Mes'] == m_sel].copy()
                
                if not df_mes_actual.empty:
                    # 1. KPIs Lavadero
                    total_lavados = len(df_mes_actual)
                    promedio_tiempo = int(df_mes_actual['Mins'].mean())
                    dias_con_lavado = df_mes_actual['Fecha'].dt.date.nunique()
                    promedio_diario = round(total_lavados / dias_con_lavado, 1) if dias_con_lavado > 0 else 0
                    
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Total Lavados", f"{total_lavados} autos")
                    m2.metric("Promedio Diario", f"{promedio_diario} lavados/día")
                    m3.metric("Tiempo Promedio", f"{promedio_tiempo} min")
                    
                    # 2. Gráfico Evolución
                    df_m = df_mes_actual.groupby('Fecha').agg(Lavados=('Fecha','count'), Promedio=('Mins','mean')).reset_index()
                    fig_hist = go.Figure()
                    fig_hist.add_trace(go.Bar(x=df_m['Fecha'].dt.strftime('%d/%m'), y=df_m['Lavados'], name='Autos', marker_color='#00235d', yaxis='y'))
                    fig_hist.add_trace(go.Scatter(x=df_m['Fecha'].dt.strftime('%d/%m'), y=df_m['Promedio'], name='Promedio', line=dict(color='#fbc02d', width=4), yaxis='y2'))
                    fig_hist.update_layout(yaxis=dict(title="Autos"), yaxis2=dict(title="Minutos", overlaying="y", side="right"), legend=dict(orientation="h", y=1.1))
                    st.plotly_chart(fig_hist, use_container_width=True)

                    # 3. Tabla Detalle Operaciones
                    st.markdown("### 🕵️ Detalle de Operaciones")
                    df_detail = df_mes_actual.copy()
                    df_detail['Fecha'] = df_detail['Fecha'].dt.strftime('%d/%m/%Y')
                    st.dataframe(df_detail[['Fecha', 'Patente', 'Asesor', 'Mins']], use_container_width=True, hide_index=True)
            
            st.markdown("---")
            
            # --- SECCIÓN TALLER (Indicadores) ---
            st.subheader(f"🔧 Indicadores Taller - {m_sel}")
            df_h_taller = pd.DataFrame(historial_taller)
            
            if not df_h_taller.empty:
                df_mt = df_h_taller[df_h_taller['Mes'] == m_sel]
                if not df_mt.empty:
                    total_turnos = len(df_mt)
                    vinieron = df_mt['Vino'].sum()
                    ausentes = total_turnos - vinieron
                    recuperados = df_mt['Rec'].sum()
                    sobreturnos = len(df_mt[~df_mt['DMS']])
                    servicios = df_mt['Serv'].sum()

                    tasa_asistencia = (vinieron / total_turnos * 100) if total_turnos > 0 else 0
                    tasa_recupero = (recuperados / ausentes * 100) if ausentes > 0 else 0
                    mix_servicios = (servicios / vinieron * 100) if vinieron > 0 else 0

                    k1, k2, k3, k4, k5 = st.columns(5)
                    k1.metric("Asistencia", f"{int(tasa_asistencia)}%", f"{vinieron}/{total_turnos}")
                    k2.metric("Tasa Recupero", f"{int(tasa_recupero)}%", f"{recuperados} de {ausentes}")
                    k3.metric("Sobreturnos", sobreturnos, "Adicionales")
                    k4.metric("Servicios", servicios)
                    k5.metric("Mix Servicios", f"{int(mix_servicios)}%", "s/Ingresos")
                else:
                    st.info("No hay datos de taller para este mes.")
            else:
                st.info("No hay datos históricos de taller.")
        else:
            st.warning("No hay datos históricos registrados.")
            
    with tab4:
        st.subheader(f"Gestión de Turnos - {fecha_sel.strftime('%d/%m/%Y')}")
        if turnos_eficiencia:
            df_t = pd.DataFrame(turnos_eficiencia)
            aus_df = df_t[df_t['vino'] == False]
            vin_df = df_t[df_t['vino'] == True]
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Turnos Taller", len(df_t))
            c2.metric("Vinieron", len(vin_df))
            c3.metric("No Vinieron", len(aus_df), delta_color="inverse")
            c4.metric("Show-up Rate", f"{int(len(vin_df)/len(df_t)*100)}%" if len(df_t)>0 else "0%")

            st.markdown("---")
            col_list1, col_list2 = st.columns(2)
            with col_list1:
                st.markdown("### ❌ Clientes Ausentes")
                for _, a in aus_df.iterrows():
                    with st.container():
                        r = st.columns([1, 2, 1])
                        r[0].write(f"**{a['dom']}**")
                        r[1].write(f"<small>{a['cli']}</small>", unsafe_allow_html=True)
                        if not a['rec'] and st.button("Recuperar", key=f"r_{a['fila']}"):
                            hoja.update_cell(a['fila'], IDX_RECUPERO+1, "SI"); st.rerun()
                        elif a['rec']: r[2].write("✅")
            with col_list2:
                st.markdown("### 📋 Resumen por Tipo")
                st.write(f"DMS Programados: {len(df_t[df_t['dms']])}")
                st.write(f"Adicionales (13:00): {len(df_t[~df_t['dms']])}")
                st.write(f"Servicios Realizados: {len(vin_df[vin_df['serv'] == True])}")
            
            st.markdown("---")
            g1, g2 = st.columns(2)
            with g1: st.plotly_chart(px.pie(df_t, names='vino', title="Presentes vs Ausentes", color_discrete_sequence=['#2e7d32', '#d32f2f']), use_container_width=True)
            with g2: st.plotly_chart(px.pie(df_t, names='serv', title="Servicios vs Otros", color_discrete_sequence=['#00235d', '#fbc02d']), use_container_width=True)
        else: st.info("Sin datos de taller para esta fecha.")

    with tab5:
        st.subheader("💰 Control de Costos e Insumos")
        
        # 1. Cargar datos de la hoja de gastos
        hoja_gastos = conectar_sheet_gastos()
        if hoja_gastos:
            raw_gastos = hoja_gastos.get_all_values()
            df_gastos = pd.DataFrame(raw_gastos[1:], columns=raw_gastos[0]) if len(raw_gastos) > 1 else pd.DataFrame(columns=["Fecha", "Insumo", "Cantidad", "Unidad", "Costo Total", "Responsable"])
        else:
            df_gastos = pd.DataFrame(columns=["Fecha", "Insumo", "Cantidad", "Unidad", "Costo Total", "Responsable"])

        col_form, col_dash = st.columns([1, 2.5])
        lista_insumos = [
            "Desengrasante", "Shampoo", "Caucho", "Silicona", "Antigrasa", 
            "Guantes", "Rejilla de Microfibra", "Manopla rejilla", 
            "Cepillo", "Secador", "Perfume aerosol", "Esponja p/Caucho"
        ]
        
        # --- SECTOR IZQUIERDO: FORMULARIO DE CARGA ---
        with col_form:
            st.markdown("### 📥 Nueva Reposición")
            with st.form(key="form_gastos", clear_on_submit=True):
                fecha_gasto = st.date_input("Fecha de reposición", hoy_date)
                insumo = st.selectbox("Insumo / Producto", lista_insumos)
                
                c_cant, c_uni = st.columns([2, 1])
                cantidad = c_cant.number_input("Cantidad", min_value=0.1, step=0.5)
                # Seleccionar Unidad sugerida según el producto
                unid_sugerida = 1 if insumo in ["Guantes", "Rejilla de Microfibra", "Manopla rejilla", "Cepillo", "Secador", "Esponja p/Caucho"] else 0
                unidad = c_uni.selectbox("Unidad", ["Lts", "Unid.", "Ml"], index=unid_sugerida)
                
                costo_total = st.number_input("Costo Total ($)", min_value=0.0, step=1000.0)
                responsable = st.text_input("Responsable (Quién recibe)")
                
                submit_btn = st.form_submit_button("Registrar Gasto", type="primary", use_container_width=True)
                
                if submit_btn:
                    if hoja_gastos:
                        hoja_gastos.append_row([
                            fecha_gasto.strftime("%d/%m/%Y"), 
                            insumo, str(cantidad), unidad, str(costo_total), responsable
                        ])
                        st.success(f"✅ {insumo} registrado. Recargá la página para actualizar.")
                    else:
                        st.error("No hay conexión con la planilla de gastos.")

        # --- SECTOR DERECHO: DASHBOARD DE RENDIMIENTOS ---
        # --- SECTOR DERECHO: DASHBOARD DE RENDIMIENTOS ---
        with col_dash:
            if not df_gastos.empty:
                # Limpiar y preparar tipos de datos
                df_gastos['Fecha'] = pd.to_datetime(df_gastos['Fecha'], format='%d/%m/%Y', errors='coerce')
                
                # Limpieza a prueba de fallos (elimina signos $, cambia comas por puntos y convierte espacios vacíos en 0)
                df_gastos['Cantidad'] = df_gastos['Cantidad'].astype(str).str.replace('$', '', regex=False).str.replace(',', '.')
                df_gastos['Cantidad'] = pd.to_numeric(df_gastos['Cantidad'], errors='coerce').fillna(0)
                
                df_gastos['Costo Total'] = df_gastos['Costo Total'].astype(str).str.replace('$', '', regex=False).str.replace(',', '.')
                df_gastos['Costo Total'] = pd.to_numeric(df_gastos['Costo Total'], errors='coerce').fillna(0)
                
                df_autos = pd.DataFrame(historial_global) 
                
                # --- SELECTOR DE MES ---
                meses_gastos = df_gastos['Fecha'].dt.strftime('%Y-%m').dropna().unique().tolist()
                meses_autos = [x['Mes'] for x in df_autos.to_dict('records')] if not df_autos.empty and 'Mes' in df_autos.columns else []
                meses_disp_gastos = sorted(list(set(meses_gastos + meses_autos + [now_dt.strftime("%Y-%m")])), reverse=True)
                mes_sel_gastos = st.selectbox("📅 Seleccionar Mes para Resumen:", meses_disp_gastos)

                # --- KPIs DEL MES ---
                gastos_mes = df_gastos[df_gastos['Fecha'].dt.strftime('%Y-%m') == mes_sel_gastos]
                costo_total_mes = gastos_mes['Costo Total'].sum()
                autos_mes = len(df_autos[df_autos['Mes'] == mes_sel_gastos]) if not df_autos.empty and 'Mes' in df_autos.columns else 0
                costo_x_auto = (costo_total_mes / autos_mes) if autos_mes > 0 else 0

                st.markdown(f"### 📊 Resumen Mensual - {mes_sel_gastos}")
                k1, k2, k3 = st.columns(3)
                k1.metric("Gasto Total Mes", f"${costo_total_mes:,.0f}")
                k2.metric("Autos Lavados", autos_mes)
                k3.metric("Costo Promedio x Auto", f"${costo_x_auto:,.2f}")
                
                st.markdown("---")
                
                # --- 1. VISTA GENERAL DE COMPRAS DEL MES ---
                st.markdown(f"### 🛒 ¿Qué se compró en {mes_sel_gastos}?")
                if not gastos_mes.empty:
                    df_compras_vista = gastos_mes[['Fecha', 'Insumo', 'Cantidad', 'Unidad', 'Costo Total', 'Responsable']].copy()
                    df_compras_vista['Fecha'] = df_compras_vista['Fecha'].dt.strftime('%d/%m/%Y')
                    df_compras_vista['Costo Total'] = df_compras_vista['Costo Total'].apply(lambda x: f"${x:,.2f}")
                    st.dataframe(df_compras_vista, use_container_width=True, hide_index=True)
                else:
                    st.info(f"No hay gastos registrados en el mes de {mes_sel_gastos}.")

                st.markdown("---")

                # --- 2. ESTADO GENERAL DE RENDIMIENTOS (TODOS LOS INSUMOS) ---
                st.markdown("### 🔍 Estado General de Rendimientos y Stock")
                
                datos_rendimiento = []
                insumos_con_compras = df_gastos['Insumo'].unique()
                hace_30_dias = (now_dt - timedelta(days=30)).replace(tzinfo=None)
                autos_ultimos_30 = len(df_autos[df_autos['Fecha'] >= hace_30_dias])
                promedio_autos_dia = autos_ultimos_30 / 30 if autos_ultimos_30 > 0 else 1
                
                for ins in insumos_con_compras:
                    df_i = df_gastos[df_gastos['Insumo'] == ins].sort_values('Fecha')
                    if len(df_i) >= 2 and not df_autos.empty:
                        f_ini_c = df_i.iloc[-2]['Fecha']
                        f_fin_c = df_i.iloc[-1]['Fecha']
                        cant_usada = df_i.iloc[-2]['Cantidad']
                        unidad_ins = df_i.iloc[-2]['Unidad']
                        stock_actual = df_i.iloc[-1]['Cantidad']
                        autos_c = len(df_autos[(df_autos['Fecha'] >= f_ini_c) & (df_autos['Fecha'] < f_fin_c)])
                        
                        if autos_c > 0:
                            rend_x_auto = cant_usada / autos_c
                            consumo_diario_est = rend_x_auto * promedio_autos_dia
                            dias_duracion = stock_actual / consumo_diario_est if consumo_diario_est > 0 else 0
                            fecha_prev = f_fin_c + timedelta(days=dias_duracion)
                            estado = "🔴 CRÍTICO" if fecha_prev.date() <= (now_dt.date() + timedelta(days=3)) else "🟢 NORMAL"
                            
                            datos_rendimiento.append({
                                "Insumo": ins,
                                "Rendimiento": f"{rend_x_auto:.3f} {unidad_ins}/auto",
                                "Ciclo Actual": f"{autos_c} autos",
                                "Stock Actual": f"{stock_actual} {unidad_ins}",
                                "Próx. Reposición": fecha_prev.strftime("%d/%m"),
                                "Estado": estado
                            })
                
                if datos_rendimiento:
                    st.dataframe(pd.DataFrame(datos_rendimiento), use_container_width=True, hide_index=True)
                else:
                    st.info("Se necesitan al menos 2 reposiciones de un mismo insumo para empezar a calcular su rendimiento general.")

                st.markdown("---")
                
                # --- 3. ANÁLISIS DETALLADO DEL INSUMO ---
                st.markdown("### 🔍 Análisis Detallado por Insumo")
                insumo_analisis = st.selectbox("Ver indicadores y evolución histórica de:", insumos_con_compras)
                
                df_insumo = df_gastos[df_gastos['Insumo'] == insumo_analisis].sort_values('Fecha')
                
                if len(df_insumo) >= 2 and not df_autos.empty:
                    # Extraer datos del último ciclo
                    f_ini_c = df_insumo.iloc[-2]['Fecha']
                    f_fin_c = df_insumo.iloc[-1]['Fecha']
                    cant_usada = df_insumo.iloc[-2]['Cantidad']
                    unidad_ins = df_insumo.iloc[-2]['Unidad']
                    stock_actual = df_insumo.iloc[-1]['Cantidad']
                    autos_c = len(df_autos[(df_autos['Fecha'] >= f_ini_c) & (df_autos['Fecha'] < f_fin_c)])
                    
                    if autos_c > 0:
                        rend_x_auto = cant_usada / autos_c
                        
                        # --- TARJETAS DE INDICADORES (A TODO ANCHO) ---
                        st.markdown("<br>", unsafe_allow_html=True)
                        m1, m2, m3 = st.columns(3)
                        m1.metric("Rendimiento del Ciclo", f"{rend_x_auto:.3f} {unidad_ins}/auto")
                        m2.metric("Autos Lavados en Ciclo", f"{autos_c}")
                        m3.metric("Stock Actual Restante", f"{stock_actual} {unidad_ins}")
                        st.markdown("<br>", unsafe_allow_html=True)
                        
                        # --- GRÁFICO DE EVOLUCIÓN HISTÓRICA ---
                        historial_rend = []
                        for i in range(len(df_insumo) - 1):
                            f_ini_h = df_insumo.iloc[i]['Fecha']
                            f_fin_h = df_insumo.iloc[i+1]['Fecha']
                            cant_h = df_insumo.iloc[i]['Cantidad']
                            costo_h = df_insumo.iloc[i]['Costo Total']
                            autos_h = len(df_autos[(df_autos['Fecha'] >= f_ini_h) & (df_autos['Fecha'] < f_fin_h)])
                            
                            if autos_h > 0:
                                historial_rend.append({
                                    "Ciclo": f"{f_ini_h.strftime('%d/%m')}",
                                    "Rendimiento": cant_h / autos_h,
                                    "Costo x Auto": costo_h / autos_h
                                })
                        
                        if historial_rend:
                            df_hist = pd.DataFrame(historial_rend)
                            fig_evol = go.Figure()
                            fig_evol.add_trace(go.Bar(
                                x=df_hist['Ciclo'], y=df_hist['Costo x Auto'], 
                                name='$/Auto', marker_color='#fbc02d', opacity=0.6, yaxis='y2'
                            ))
                            fig_evol.add_trace(go.Scatter(
                                x=df_hist['Ciclo'], y=df_hist['Rendimiento'], 
                                mode='lines+markers+text', name='Consumo', 
                                line=dict(color='#00235d', width=3), 
                                text=df_hist['Rendimiento'].apply(lambda x: f"{x:.2f}"), 
                                textposition="top center"
                            ))
                            fig_evol.update_layout(
                                margin=dict(t=30, b=0, l=0, r=0), 
                                yaxis=dict(title=f"{unidad_ins}/Auto", side="left"), 
                                yaxis2=dict(title="$/Auto", overlaying="y", side="right", showgrid=False), 
                                legend=dict(orientation="h", y=1.2, x=0)
                            )
                            st.plotly_chart(fig_evol, use_container_width=True)
                    else:
                        st.info("No hay autos registrados en este ciclo para calcular el rendimiento.")
                else:
                    st.info("Se necesitan al menos 2 reposiciones cargadas para mostrar los indicadores de este insumo.")
            else:
                st.info("La planilla de gastos está vacía. Registrá el primer gasto en el panel izquierdo.")

        # --- AÑADIMOS LA TORTA EN LA COLUMNA IZQUIERDA (DEBAJO DEL FORMULARIO) ---
        if not df_gastos.empty:
            with col_form:
                st.markdown("---")
                st.markdown(f"### 🥧 Gastos de {mes_sel_gastos}")
                if not gastos_mes.empty:
                    fig_pie = px.pie(gastos_mes, values='Costo Total', names='Insumo', hole=0.4)
                    fig_pie.update_layout(
                        margin=dict(t=10, b=0, l=0, r=0),
                        legend=dict(orientation="h", y=-0.3, x=0) # Leyenda abajo para que entre bien en la columna
                    )
                    st.plotly_chart(fig_pie, use_container_width=True)
                else:
                    st.info("Sin datos para graficar en este mes.")

        else:
                    st.info("Sin datos para graficar en este mes.")

        with tab6:
            st.subheader("👨‍🔧 Seguimiento de Órdenes y Vehículos en Taller")
            
            hoja_asesores = conectar_sheet_asesores()
            if hoja_asesores:
                raw_asesores = hoja_asesores.get_all_values()
                
                if len(raw_asesores) > 1:
                    headers = [h.strip() if h.strip() else f"Col_{idx}" for idx, h in enumerate(raw_asesores[0])]
                    df_ase = pd.DataFrame(raw_asesores[1:], columns=headers)
                    df_ase = df_ase[df_ase.apply(lambda r: r.str.strip().any(), axis=1)].copy()
                    
                    col_asesor = next((c for c in headers if "ASESOR" in c.upper()), None)
                    col_estado = next((c for c in headers if "ESTADO" in c.upper() or "SITUACION" in c.upper() or "SITUACIÓN" in c.upper()), None)
                    
                    col_f1, col_f2 = st.columns([1.5, 2.5])
                    with col_f1:
                        if col_asesor:
                            lista_asesores = sorted([a for a in df_ase[col_asesor].unique() if a.strip() != ""])
                            asesor_sel = st.selectbox("🔍 Filtrar por Asesor:", ["Todos"] + lista_asesores)
                        else:
                            asesor_sel = "Todos"
                            st.warning("No se detectó una columna llamada 'Asesor' en el encabezado.")
                    
                    if col_asesor and asesor_sel != "Todos":
                        df_filtrado = df_ase[df_ase[col_asesor] == asesor_sel].copy()
                    else:
                        df_filtrado = df_ase.copy()
                    
                    st.markdown("---")
                    
                    total_autos = len(df_filtrado)
                    if col_estado:
                        conteo_estados = df_filtrado[col_estado].value_counts()
                        cols_kpi = st.columns(min(len(conteo_estados) + 1, 5))
                        cols_kpi[0].metric("Total Vehículos", total_autos)
                        for idx, (est_nombre, cant) in enumerate(conteo_estados.items()):
                            if idx + 1 < len(cols_kpi):
                                label_est = est_nombre if est_nombre.strip() else "Sin Estado"
                                cols_kpi[idx + 1].metric(label_est, cant)
                    else:
                        st.metric("Total Vehículos en Seguimiento", total_autos)
                    
                    st.markdown("---")
                    
                    cg1, cg2 = st.columns(2)
                    with cg1:
                        if col_asesor:
                            df_resumen_ase = df_ase[df_ase[col_asesor].str.strip() != ""].groupby(col_asesor).size().reset_index(name='Vehículos')
                            fig_ase = px.bar(
                                df_resumen_ase, x=col_asesor, y='Vehículos', text='Vehículos',
                                title="Carga de Trabajo por Asesor (Total Taller)",
                                color_discrete_sequence=['#00235d']
                            )
                            fig_ase.update_layout(margin=dict(t=35, b=0, l=0, r=0))
                            st.plotly_chart(fig_ase, use_container_width=True)
                    
                    with cg2:
                        if col_estado:
                            df_resumen_est = df_filtrado.copy()
                            df_resumen_est[col_estado] = df_resumen_est[col_estado].replace("", "Sin Estado")
                            fig_est = px.pie(
                                df_resumen_est, names=col_estado, hole=0.4,
                                title=f"Distribución por Estado ({asesor_sel})",
                                color_discrete_sequence=['#00235d', '#fbc02d', '#2e7d32', '#d32f2f', '#17a2b8', '#6c757d']
                            )
                            fig_est.update_layout(margin=dict(t=35, b=0, l=0, r=0))
                            st.plotly_chart(fig_est, use_container_width=True)
                    
                    st.markdown("---")
                    
                    st.markdown(f"### 📋 Detalle de Órdenes ({asesor_sel})")
                    cols_visibles = [c for c in df_filtrado.columns if not c.startswith("Col_")]
                    st.dataframe(df_filtrado[cols_visibles], use_container_width=True, hide_index=True)
                else:
                    st.info("La pestaña ASESORES aún no tiene registros cargados debajo de los encabezados.")

if __name__ == "__main__":
    main()
