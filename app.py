import streamlit as st
import datetime
import calendar
import io
from docxtpl import DocxTemplate
from num2words import num2words

# --- MOTOR MATEMÁTICO ---
def dias_comerciales(inicio, fin):
    d1, d2 = inicio.day, fin.day
    if d1 == 31: d1 = 30
    if d2 == 31 and d1 == 30: d2 = 30
    return max(0, (fin.year - inicio.year) * 360 + (fin.month - inicio.month) * 30 + (d2 - d1) + 1)

def meses_completos(inicio, fin):
    meses, curr_y, curr_m = 0, inicio.year, inicio.month
    while True:
        ult_dia = calendar.monthrange(curr_y, curr_m)[1]
        if inicio <= datetime.date(curr_y, curr_m, 1) and fin >= datetime.date(curr_y, curr_m, ult_dia):
            meses += 1
        curr_m += 1
        if curr_m > 12: curr_m, curr_y = 1, curr_y + 1
        if datetime.date(curr_y, curr_m, 1) > fin: break
    return meses

# --- INTERFAZ WEB ---
st.set_page_config(page_title="Agente de Liquidaciones", layout="wide")
st.title("🤖 Motor de Liquidaciones y Deudas Históricas")

col1, col2, col3 = st.columns(3)

with col1:
    empresa = st.text_input("Razón Social", "EL LEÑADOR JV E.I.R.L.")
    ruc = st.text_input("RUC", "20610523421")
    nombre = st.text_input("Nombres del Trabajador")
    dni = st.text_input("DNI")
    sistema_pension = st.selectbox("Sistema Pensión (Para Vac. y Remuneración)", ["AFP (12.96%)", "ONP (13%)", "No (0%)"])
    tasa_pension = 0.0 if "No" in sistema_pension else (13.0 if "ONP" in sistema_pension else 12.96)
    sis_pen_nombre = "AFP" if "AFP" in sistema_pension else ("ONP" if "ONP" in sistema_pension else "N/A")

with col2:
    f_ingreso = st.date_input("Fecha de Ingreso", datetime.date(2023, 1, 1))
    f_cese = st.date_input("Fecha de Cese", datetime.date(2023, 6, 15))
    sueldo_base = st.number_input("Sueldo Básico (S/)", value=1600.0)
    asig_fam = st.number_input("Asig. Familiar (S/)", value=0.0)
    
    st.markdown("---")
    st.markdown("**Deudas Históricas (Periodos Anteriores)**")
    deuda_vac = st.number_input("Deuda Vacaciones (Días pasados)", value=0)
    deuda_cts = st.number_input("Deuda CTS (Días pasados)", value=0)
    deuda_grati = st.number_input("Deuda Grati (Meses pasados)", value=0)

with col3:
    regimen = st.selectbox("Régimen Laboral", ["Microempresa", "Pequeña Empresa", "General"])
    dar_liberalidad_mype = st.checkbox("MYPE: Dar CTS y Grati como Liberalidad") if regimen == "Microempresa" else False
    
    dias_rem = st.number_input("Días remuneración del último mes", value=5)
    propinas = st.number_input("Propinas a liquidar (S/)", value=40.0)
    monto_gracioso = st.number_input("Suma Graciosa (Art. 57) S/", value=0.0)

# --- CÁLCULOS Y WORD ---
if st.button("🚀 Procesar Liquidación y Exportar Boleta", type="primary", use_container_width=True):
    base = sueldo_base + asig_fam
    fac_vac = 1.0 if regimen == "General" else 0.5
    fac_cts_grati = 1.0 if regimen == "General" else (0.5 if regimen == "Pequeña Empresa" or dar_liberalidad_mype else 0.0)
    
    # 1. Vacaciones (Trunco + Histórico)
    lista_vac = []
    dias_vac_trunco = dias_comerciales(f_ingreso, f_cese)
    if deuda_vac > 0:
        lista_vac.append({"periodo": "Periodo Anterior", "meses": round(deuda_vac/30,2), "subtotal": f"{(base/30)*(deuda_vac)*fac_vac:,.2f}"})
    subt_vac_trunco = (base/30)*dias_vac_trunco*fac_vac
    lista_vac.append({"periodo": f"Trunco {f_cese.year}", "meses": round(dias_vac_trunco/30,2), "subtotal": f"{subt_vac_trunco:,.2f}"})
    
    vac_bruto = sum(float(v["subtotal"].replace(",","")) for v in lista_vac)
    retencion_vac = vac_bruto * (tasa_pension / 100)
    vac_neto = vac_bruto - retencion_vac

    # 2. CTS
    lista_cts = []
    rc_cts = base + (base*fac_cts_grati)/6 if fac_cts_grati > 0 else 0.0
    dias_cts_trunco = dias_comerciales(f_ingreso, f_cese)
    if deuda_cts > 0 and fac_cts_grati > 0:
        lista_cts.append({"periodo": "Semestre Anterior", "dias": deuda_cts, "subtotal": f"{(rc_cts/360)*deuda_cts*fac_cts_grati:,.2f}"})
    if fac_cts_grati > 0:
        subt_cts_trunco = (rc_cts/360)*dias_cts_trunco*fac_cts_grati
        lista_cts.append({"periodo": f"Trunco {f_cese.year}", "dias": dias_cts_trunco, "subtotal": f"{subt_cts_trunco:,.2f}"})
    cts_total = sum(float(c["subtotal"].replace(",","")) for c in lista_cts) if lista_cts else 0.0

    # 3. Grati
    lista_grati = []
    meses_grati_trunco = meses_completos(f_ingreso, f_cese)
    if deuda_grati > 0 and fac_cts_grati > 0:
        lista_grati.append({"periodo": "Semestre Anterior", "meses": deuda_grati, "subtotal": f"{(base/6)*deuda_grati*fac_cts_grati:,.2f}"})
    if meses_grati_trunco > 0 and fac_cts_grati > 0:
        subt_grati_trunco = (base/6)*meses_grati_trunco*fac_cts_grati
        lista_grati.append({"periodo": f"Trunco {f_cese.year}", "meses": meses_grati_trunco, "subtotal": f"{subt_grati_trunco:,.2f}"})
    grati_base = sum(float(g["subtotal"].replace(",","")) for g in lista_grati) if lista_grati else 0.0
    bono_9 = grati_base * 0.09
    grati_total = grati_base + bono_9

    # 4. Remuneración
    rem_bruta = (base/30) * dias_rem
    retencion_rem = rem_bruta * (tasa_pension / 100)
    rem_neto = rem_bruta - retencion_rem

    # Totales
    total_neto = vac_neto + cts_total + grati_total + rem_neto + propinas + monto_gracioso
    parte_entera = int(total_neto)
    parte_decimal = int(round((total_neto - parte_entera) * 100))
    total_letras = f"{num2words(parte_entera, lang='es').upper()} CON {parte_decimal:02d}/100 SOLES"

    texto_conf = f"RECIBÍ CONFORME de {empresa} el monto total neto. Ratifico mi aceptación... (Art. 26 Constitución)." if regimen == "Microempresa" else f"RECIBÍ CONFORME de {empresa} mis beneficios (D.Leg. 650, 27735 y 728)... (Art. 26 Constitución)."

    # Preparar el paquete para Word
    contexto = {
        "empresa": empresa, "ruc": ruc, "nombre": nombre, "dni": dni, "regimen": regimen, 
        "f_ingreso": f_ingreso.strftime("%d/%m/%Y"), "f_cese": f_cese.strftime("%d/%m/%Y"),
        "sueldo": f"{sueldo_base:,.2f}", "asig_fam": f"{asig_fam:,.2f}",
        "sis_pen": sis_pen_nombre, "tasa_pension": tasa_pension,
        
        "lista_vac": lista_vac, "vac_bruto": f"{vac_bruto:,.2f}", "retencion_vac": f"{retencion_vac:,.2f}", "vac_neto": f"{vac_neto:,.2f}",
        
        "mostrar_liberalidad": dar_liberalidad_mype,
        
        "mostrar_cts": cts_total > 0, "lista_cts": lista_cts, "cts_total": f"{cts_total:,.2f}",
        
        "mostrar_grati": grati_base > 0, "lista_grati": lista_grati, 
        "grati_base": f"{grati_base:,.2f}", "bono_9": f"{bono_9:,.2f}", "grati_total": f"{grati_total:,.2f}",
        
        "mostrar_remuneracion": dias_rem > 0, "dias_rem": dias_rem, "sub_rem": f"{rem_bruta:,.2f}",
        "retencion_rem": f"{retencion_rem:,.2f}", "rem_neto": f"{rem_neto:,.2f}",
        
        "mostrar_suma": monto_gracioso > 0, "monto_gracioso": f"{monto_gracioso:,.2f}",
        "mostrar_propinas": propinas > 0, "propinas": f"{propinas:,.2f}",
        
        "total_neto": f"{total_neto:,.2f}", "total_letras": total_letras, "texto_conformidad": texto_conf.upper()
    }

    try:
        doc = DocxTemplate("PLANTILLA.docx")
        doc.render(contexto)
        bio = io.BytesIO()
        doc.save(bio)
        st.success("✅ ¡Boleta generada con éxito!")
        st.download_button("📄 Descargar Boleta (Word)", data=bio.getvalue(), file_name=f"Liquidacion_{dni}.docx")
    except Exception as e:
        st.error(f"Error: Guarda tu archivo de Word como 'PLANTILLA.docx' en esta misma carpeta. Detalle: {e}")