import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime, date

# --- AYARLAR ---
DB_NAME = "arac_veritabani.db"
UYARI_GUN_SINIRI = 30  # 30 gün kala uyarı başlar

# Sayfa Ayarları
st.set_page_config(page_title="Araç Asistanı", page_icon="🚗", layout="wide")

# --- CSS İLE GÖRSELLİK ---
st.markdown("""
    <style>
    .stMetric {
        background-color: #f0f2f6;
        padding: 10px;
        border-radius: 10px;
    }
    .stAlert {
        padding: 10px;
        border-radius: 5px;
    }
    </style>
    """, unsafe_allow_html=True)

# --- VERİTABANI FONKSİYONLARI ---
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    # Tablo yoksa oluştur
    c.execute('''CREATE TABLE IF NOT EXISTS araclar
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  plaka TEXT UNIQUE, 
                  model TEXT, 
                  vize_tarihi DATE, 
                  sigorta_tarihi DATE, 
                  mtv_tarihi DATE,
                  bakim_km INTEGER,
                  guncel_km INTEGER)''')
    conn.commit()
    conn.close()

def arac_ekle(plaka, model, vize, sigorta, mtv, bakim_km, guncel_km):
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("INSERT INTO araclar (plaka, model, vize_tarihi, sigorta_tarihi, mtv_tarihi, bakim_km, guncel_km) VALUES (?,?,?,?,?,?,?)", 
                  (plaka, model, vize, sigorta, mtv, bakim_km, guncel_km))
        conn.commit()
        conn.close()
        return True, "Eklendi"
    except sqlite3.IntegrityError:
        return False, "Bu plaka zaten kayıtlı!"
    except Exception as e:
        return False, str(e)

def veri_getir():
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql("SELECT * FROM araclar", conn)
    conn.close()
    return df

def arac_sil(arac_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM araclar WHERE id=?", (arac_id,))
    conn.commit()
    conn.close()

# --- HESAPLAMA FONKSİYONLARI ---
def gun_hesapla(tarih_str):
    if not tarih_str: return 9999, "Yok"
    hedef = datetime.strptime(tarih_str, "%Y-%m-%d").date()
    kalan = (hedef - date.today()).days
    return kalan, hedef.strftime("%d.%m.%Y")

def durum_renk(kalan_gun):
    if kalan_gun < 0: return "🔴 SÜRESİ GEÇTİ"
    elif kalan_gun <= UYARI_GUN_SINIRI: return "🟠 AZ KALDI"
    else: return "🟢 GÜNCEL"

# --- UYGULAMA BAŞLANGICI ---
init_db()

# BAŞLIK
st.title("🚗 Filo & Araç Takip Paneli")
st.markdown("---")

# 1. SIDEBAR (EKLEME FORMU)
with st.sidebar:
    st.header("📝 Yeni Araç Kaydı")
    with st.form("ekleme_formu", clear_on_submit=True):
        p_plaka = st.text_input("Plaka (Örn: 34ABC123)").upper().replace(" ", "")
        p_model = st.text_input("Araç Model/Marka")
        p_vize = st.date_input("Muayene Bitiş Tarihi")
        p_sigorta = st.date_input("Sigorta Bitiş Tarihi")
        p_mtv = st.date_input("MTV Son Ödeme")
        col_km1, col_km2 = st.columns(2)
        p_bakim = col_km1.number_input("Sonraki Bakım KM", min_value=0, step=1000)
        p_guncel = col_km2.number_input("Güncel KM", min_value=0, step=100)
        
        btn_ekle = st.form_submit_button("Aracı Kaydet")
        
        if btn_ekle:
            if p_plaka:
                durum, mesaj = arac_ekle(p_plaka, p_model, p_vize, p_sigorta, p_mtv, p_bakim, p_guncel)
                if durum: st.success(f"{p_plaka} Kaydedildi!")
                else: st.error(mesaj)
            else:
                st.warning("Plaka girmelisiniz.")

# 2. VERİ ANALİZİ VE DASHBOARD
df = veri_getir()

if not df.empty:
    # --- ÜST METRİKLER ---
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Toplam Araç", len(df))
    
    # Acil durum sayacı
    acil_durumlar = 0
    uyari_listesi = []

    # Veriyi işle
    islenmis_veri = []
    for _, row in df.iterrows():
        k_vize, f_vize = gun_hesapla(row['vize_tarihi'])
        k_sigorta, f_sigorta = gun_hesapla(row['sigorta_tarihi'])
        k_mtv, f_mtv = gun_hesapla(row['mtv_tarihi'])
        
        # KM Bakım durumu
        bakim_kalan = row['bakim_km'] - row['guncel_km']
        
        # Uyarı kontrolü
        durum_text = "Sorun Yok"
        if any(x < 0 for x in [k_vize, k_sigorta, k_mtv]) or bakim_kalan < 0:
            acil_durumlar += 1
            durum_text = "🚨 ACİL"
            uyari_listesi.append(f"**{row['plaka']}**: Evrak veya bakım süresi geçmiş!")
        elif any(x <= UYARI_GUN_SINIRI for x in [k_vize, k_sigorta, k_mtv]) or bakim_kalan < 1000:
            acil_durumlar += 1
            durum_text = "⚠️ DİKKAT"
            uyari_listesi.append(f"**{row['plaka']}**: İşlem zamanı yaklaşıyor.")

        islenmis_veri.append({
            "ID": row['id'],
            "Plaka": row['plaka'],
            "Model": row['model'],
            "Vize (Gün)": k_vize,
            "Sigorta (Gün)": k_sigorta,
            "MTV (Gün)": k_mtv,
            "Bakıma Kalan KM": bakim_kalan,
            "Durum": durum_text
        })
    
    col2.metric("İşlem Gerektiren", acil_durumlar, delta_color="inverse")
    
    # --- TABLO GÖRÜNÜMÜ ---
    df_goster = pd.DataFrame(islenmis_veri)
    
    st.subheader("📊 Araç Durum Özeti")
    
    # Tabloyu renklendirme fonksiyonu
    def renk_ver(val):
        color = 'white'
        if val == "🚨 ACİL": color = '#ffcccc' # Açık kırmızı
        elif val == "⚠️ DİKKAT": color = '#ffedcc' # Açık turuncu
        return f'background-color: {color}; color: black'

    st.dataframe(
        df_goster.style.applymap(renk_ver, subset=['Durum']),
        use_container_width=True,
        hide_index=True,
        column_config={
            "ID": None # ID gizle
        }
    )

    # --- DETAYLI UYARILAR ---
    if uyari_listesi:
        st.subheader("📢 Uyarılar")
        for uyari in uyari_listesi:
            if "geçmiş" in uyari:
                st.error(uyari)
            else:
                st.warning(uyari)
    else:
        st.success("Tüm araçların durumu harika! 🎉")

    # --- SİLME İŞLEMİ ---
    with st.expander("🗑️ Araç Sil"):
        sil_secim = st.selectbox("Silinecek Plakayı Seç", df['plaka'].tolist())
        if st.button("Seçili Aracı Sil"):
            arac_id = df[df['plaka'] == sil_secim]['id'].values[0]
            arac_sil(int(arac_id))
            st.success("Araç silindi, liste güncelleniyor...")
            st.rerun()

else:
    st.info("👋 Henüz kayıtlı araç yok. Sol menüden ilk aracınızı ekleyin.")