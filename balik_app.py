from datetime import datetime, timedelta
import streamlit as st
import ephem
import requests
import pandas as pd

WEATHER_API_KEY = "65630b6834554116aad145951253007"

# 🌤️ Anlık hava durumu
def hava_durumu_bilgi(il, ilce):
    try:
        query = f"{ilce}, {il}, Turkey"
        url = f"http://api.weatherapi.com/v1/current.json?key={WEATHER_API_KEY}&q={query}&lang=tr"
        response = requests.get(url)
        data = response.json()
        return {
            "sıcaklık": data["current"]["temp_c"],
            "hissedilen": data["current"]["feelslike_c"],
            "rüzgar_kmh": data["current"]["wind_kph"],
            "rüzgar_yonu": data["current"]["wind_dir"],
            "rüzgar_derece": data["current"]["wind_degree"],
            "basinc": data["current"]["pressure_mb"],
            "bulut": data["current"]["cloud"],
            "durum": data["current"]["condition"]["text"]
        }
    except Exception as e:
        return {"hata": str(e)}

# 📆 5 günlük hava tahmini
def hava_tahmini_cek(il, ilce):
    try:
        query = f"{ilce}, {il}, Turkey"
        current_url = f"http://api.weatherapi.com/v1/current.json?key={WEATHER_API_KEY}&q={query}&lang=tr"
        forecast_url = f"http://api.weatherapi.com/v1/forecast.json?key={WEATHER_API_KEY}&q={query}&days=5&lang=tr"

        current_data = requests.get(current_url).json()
        forecast_data = requests.get(forecast_url).json()

        tahminler = []
        onceki_basinc = current_data["current"]["pressure_mb"]

        # İlk gün: current.json verisi
        tahminler.append({
            "tarih": datetime.today().strftime("%Y-%m-%d"),
            "sicaklik": current_data["current"]["temp_c"],
            "max_rüzgar": current_data["current"]["wind_kph"],
            "basinc": current_data["current"]["pressure_mb"],
            "basinc_degisim": 0,
            "bulut": current_data["current"]["cloud"],
            "durum": current_data["current"]["condition"]["text"]
        })

        # Sonraki 4 gün: forecast.json verisi
        for day in forecast_data["forecast"]["forecastday"][1:]:
            tarih = day["date"]
            ort_sicaklik = day["day"]["avgtemp_c"]
            max_rüzgar = day["day"]["maxwind_kph"]
            ort_basinc = day["hour"][12]["pressure_mb"]
            ort_bulut = sum([h["cloud"] for h in day["hour"]]) / 24
            durum = day["day"]["condition"]["text"]

            basinc_degisim = ort_basinc - onceki_basinc
            tahminler.append({
                "tarih": tarih,
                "sicaklik": ort_sicaklik,
                "max_rüzgar": max_rüzgar,
                "basinc": ort_basinc,
                "basinc_degisim": round(basinc_degisim, 2),
                "bulut": round(ort_bulut, 1),
                "durum": durum
            })
            onceki_basinc = ort_basinc

        return tahminler
    except Exception as e:
        return [{"hata": str(e)}]



# 🎯 Hava durumu skoru
def hava_durumu_puanla(hava):
    detay = {}

    # Rüzgar
    detay["Rüzgar"] = 2 if hava["rüzgar_kmh"] <= 15 else -2 if hava["rüzgar_kmh"] > 30 else 0

    # Basınç değişimi
    degisim = hava.get("basinc_degisim", 0)
    if degisim < -2:
        detay["Basınç Değişimi"] = 1
    elif degisim > 2:
        detay["Basınç Değişimi"] = -1
    else:
        detay["Basınç Değişimi"] = 0

    # Bulut
    detay["Bulut"] = 1 if hava["bulut"] <= 60 else -1 if hava["bulut"] >= 80 else 0

    return sum(detay.values()), detay


# 🌙 Ay evresi
def ay_evresi(tarih):
    date_str = tarih.strftime("%Y/%m/%d")
    moon = ephem.Moon()
    moon.compute(date_str)
    age = ephem.Date(date_str) - ephem.previous_new_moon(date_str)
    if age < 1.5 or age > 28.5:
        return "Yeni Ay"
    elif 6.5 < age < 8.5:
        return "İlk Dördün"
    elif 13.5 < age < 15.5:
        return "Dolunay"
    elif 21.5 < age < 23.5:
        return "Son Dördün"
    else:
        return "Ara Evre"

def ay_evresi_emoji(evre):
    return {
        "Yeni Ay": "🌑",
        "İlk Dördün": "🌓",
        "Dolunay": "🌕",
        "Son Dördün": "🌗"
    }.get(evre, "🌘")

def ay_evresi_listesi(baslangic_tarihi, gun_sayisi=30):
    liste = []
    for i in range(gun_sayisi):
        tarih = baslangic_tarihi + timedelta(days=i)
        evre = ay_evresi(tarih)
        emoji = ay_evresi_emoji(evre)
        liste.append({
            "Tarih": tarih.strftime("%Y-%m-%d"),
            "Evre": evre,
            "🌙": emoji
        })
    return liste

def ay_evresi_puani(evre):
    return {"Yeni Ay": 3, "Dolunay": 2, "İlk Dördün": 1, "Son Dördün": 1}.get(evre, 0)

# 🔢 Genel skor
def skor_hesapla(evre, hava):
    detay = {}
    detay["Ay Evresi"] = ay_evresi_puani(evre)
    hava_puan, hava_detay = hava_durumu_puanla(hava)
    detay.update(hava_detay)
    toplam = 5 + detay["Ay Evresi"] + sum([v for k, v in detay.items() if k != "Ay Evresi"])
    return round(toplam, 1), detay

# --- UI ---
st.set_page_config(page_title="Balıkçılık Zamanı", layout="centered")
st.title("🐟 Balık Zamanı")

# İl / İlçe seçimi
kıyı_ilceler = {
    "Adana": ["Karataş", "Yumurtalık"],
    "Antalya": ["Alanya", "Aksu", "Demre", "Finike", "Gazipaşa", "Kaş", "Kemer", "Konyaaltı", "Manavgat", "Muratpaşa"],
    "Artvin": ["Arhavi", "Hopa"],
    "Aydın": ["Didim", "Kuşadası"],
    "Balıkesir": ["Ayvalık", "Bandırma", "Burhaniye", "Edremit", "Erdek", "Gömeç", "Marmara"],
    "Bartın": ["Amasra", "Kurucaşile"],
    "Çanakkale": ["Ayvacık", "Bozcaada", "Biga", "Eceabat", "Ezine", "Gelibolu", "Gökçeada", "Lapseki"],
    "Düzce": ["Akçakoca"],
    "Edirne": ["Enez", "Keşan"],
    "Giresun": ["Espiye", "Görele", "Keşap", "Piraziz", "Tirebolu"],
    "Hatay": ["Arsuz", "Dörtyol", "Erzin", "İskenderun", "Payas", "Samandağ"],
    "İstanbul": ["Adalar", "Bakırköy", "Beşiktaş", "Beykoz", "Beylikdüzü", "Büyükçekmece", "Çatalca", "Kadıköy", "Kartal", "Maltepe", "Pendik", "Sarıyer", "Silivri", "Şile", "Tuzla", "Üsküdar", "Zeytinburnu"],
    "İzmir": ["Aliağa", "Balçova", "Çeşme", "Dikili", "Foça", "Güzelbahçe", "Karaburun", "Karşıyaka", "Konak", "Menderes", "Narlıdere", "Seferihisar", "Urla"],
    "Kastamonu": ["Abana", "Bozkurt", "Çatalzeytin", "İnebolu", "Türkeli"],
    "Kırklareli": ["Demirköy", "Vize"],
    "Kocaeli": ["İzmit", "Kandıra", "Karamürsel"],
    "Mersin": ["Anamur", "Aydıncık", "Bozyazı", "Erdemli", "Mezitli", "Silifke", "Tarsus", "Yenişehir"],
    "Muğla": ["Bodrum", "Dalaman", "Datça", "Fethiye", "Kavaklıdere", "Köyceğiz", "Marmaris", "Milas", "Ortaca", "Ula"],
    "Ordu": ["Fatsa", "Gülyalı", "Perşembe", "Ünye"],
    "Rize": ["Ardeşen", "Çayeli", "Derepazarı", "Fındıklı", "İkizdere", "İyidere", "Pazar"],
    "Sakarya": ["Karasu", "Kaynarca", "Kocaali"],
    "Samsun": ["19 Mayıs", "Alaçam", "Atakum", "Bafra", "Canik", "İlkadım", "Ondokuzmayıs", "Tekkeköy", "Terme", "Yakakent"],
    "Sinop": ["Ayancık", "Boyabat", "Dikmen", "Erfelek", "Gerze", "Saraydüzü", "Türkeli"],
    "Tekirdağ": ["Çerkezköy", "Çorlu", "Marmaraereğlisi", "Malkara", "Muratlı", "Saray", "Süleymanpaşa", "Şarköy"],
    "Trabzon": ["Akçaabat", "Arsin", "Araklı", "Beşikdüzü", "Çarşıbaşı", "Ortahisar", "Sürmene", "Vakfıkebir", "Yomra"],
    "Yalova": ["Altınova", "Armutlu", "Çınarcık", "Çiftlikköy"],
    "Zonguldak": ["Alaplı", "Ereğli", "Kozlu", "Merkez"]
}

# Varsayılan seçimler
default_il = "Kocaeli"
default_ilce = "İzmit"

secili_il = st.selectbox("İl Seçin", list(kıyı_ilceler.keys()), index=list(kıyı_ilceler.keys()).index(default_il))
secili_ilce = st.selectbox("İlçe Seçin", kıyı_ilceler[secili_il], index=kıyı_ilceler[secili_il].index(default_ilce) if secili_il == default_il else 0)



tarih = st.date_input("Tarih Seçin", value=datetime.today())
evre = ay_evresi(tarih)

hava = hava_durumu_bilgi(secili_il, secili_ilce)

# Ay evresi
#st.subheader("🌙 Ay Evresi")
#st.write(f"📅 Tarih: {tarih.strftime('%Y-%m-%d')} — Evre: **{evre}**")

# Hava durumu
st.subheader("🌦️ Anlık Hava Durumu")
if "hata" in hava:
    st.error(hava["hata"])
else:
    st.write(f"📋 Durum: {hava['durum']}")
    st.write(f"🌡️ Sıcaklık: {hava['sıcaklık']}°C (Hissedilen: {hava['hissedilen']}°C)")
    st.write(f"💨 Rüzgar: {hava['rüzgar_kmh']} km/s ({hava['rüzgar_yonu']} {hava['rüzgar_derece']}°)")
    st.write(f"📉 Basınç: {hava['basinc']} hPa")
    st.write(f"☁️ Bulut: %{hava['bulut']}")

    skor, detay = skor_hesapla(evre, hava)
    st.subheader("🎯 Günlük Skor")
    st.success(f"Skor: {skor}/10")

#    with st.expander("📊 Skor Detayı"):
 #       for k, v in detay.items():
  #          st.write(f"🔹 {k}: {v:+}")



# 5 günlük tahmin ve ay evresi birleşik tablo
with st.expander("📊 5 Günlük Tahmine Dayalı Skor"):
    tahminler = hava_tahmini_cek(secili_il, secili_ilce)
    if "hata" in tahminler[0]:
        st.error(tahminler[0]["hata"])
    else:
        birlesik = []
        for tahmin in tahminler:
            tarih = datetime.strptime(tahmin["tarih"], "%Y-%m-%d")
            evre = ay_evresi(tarih)
            emoji = ay_evresi_emoji(evre)
            hava = {
                "rüzgar_kmh": tahmin["max_rüzgar"],
                "basinc": tahmin["basinc"],
                "basinc_degisim": tahmin["basinc_degisim"],
                "bulut": tahmin["bulut"]
            }
            skor, _ = skor_hesapla(evre, hava)

            # Basınç etkisi açıklaması
            degisim = tahmin["basinc_degisim"]
            if degisim < -2:
                basinc_efekti = "🎯 Olumlu (Düşen basınç, hareketlilik artar)"
            elif degisim > 2:
                basinc_efekti = "⚠️ Olumsuz (Yükselen basınç, av azalır)"
            else:
                basinc_efekti = "🔄 Nötr (Kararlı hava)"

            birlesik.append({
                "📅 Tarih": tahmin["tarih"],
                "🌙 Ay Evresi": f"{emoji} {evre}",
                "🎯 Skor": skor,
                "🌡️ Sıcaklık (°C)": tahmin["sicaklik"],
                "💨 Rüzgar (km/h)": tahmin["max_rüzgar"],
                "📉 Basınç (hPa)": tahmin["basinc"],
                "📈 Değişim": degisim,
                "🎣 Etki": basinc_efekti,
                "☁️ Bulut (%)": tahmin["bulut"],
                "📋 Durum": tahmin["durum"]
            })
        st.dataframe(pd.DataFrame(birlesik))








# Ay evresi takvimi
with st.expander("📆 Ay Takvimi (30 Gün)"):
    takvim = ay_evresi_listesi(tarih, 30)
    for gün in takvim:
        gün["🌙 Ay Evresi"] = f"{gün['🌙']} {gün['Evre']}"
    df = pd.DataFrame(takvim)[["Tarih", "🌙 Ay Evresi"]]
    st.dataframe(df)


import pandas as pd
import streamlit as st

# 📆 Tatlısu balıkları av takvimi ve özellikleri
tatlisu_baliklari = [
    {
        "Tür": "Turna",
        "Tür (İng)": "Northern Pike",
        "Tatlısu/Deniz": "Tatlısu",
        "Av Dönemi": "15 Haziran - 31 Mart",
        "Yasak Dönem": "1 Nisan - 14 Haziran",
        "Limit (cm)": "40 cm",
        "Limit (adet/kg)": "2 adet"
    },
    {
        "Tür": "Sazan",
        "Tür (İng)": "Common Carp",
        "Tatlısu/Deniz": "Tatlısu",
        "Av Dönemi": "1 Temmuz - 30 Nisan",
        "Yasak Dönem": "1 Mayıs - 30 Haziran",
        "Limit (cm)": "40 cm",
        "Limit (adet/kg)": "5 adet / 5 kg"
    },
    {
        "Tür": "Alabalık",
        "Tür (İng)": "Trout",
        "Tatlısu/Deniz": "Tatlısu",
        "Av Dönemi": "1 Ekim - 30 Nisan",
        "Yasak Dönem": "1 Mayıs - 30 Eylül",
        "Limit (cm)": "25 cm",
        "Limit (adet/kg)": "3 adet"
    },
    {
        "Tür": "Perch (Tatlısu Levrek)",
        "Tür (İng)": "Perch",
        "Tatlısu/Deniz": "Tatlısu",
        "Av Dönemi": "Tüm yıl",
        "Yasak Dönem": "-",
        "Limit (cm)": "-",
        "Limit (adet/kg)": "5 adet"
    },
    {
        "Tür": "Yayın",
        "Tür (İng)": "Catfish",
        "Tatlısu/Deniz": "Tatlısu",
        "Av Dönemi": "1 Temmuz - 30 Nisan",
        "Yasak Dönem": "1 Mayıs - 30 Haziran",
        "Limit (cm)": "90 cm",
        "Limit (adet/kg)": "1 adet"
    },
    {
        "Tür": "Kızılkanat",
        "Tür (İng)": "Rudd",
        "Tatlısu/Deniz": "Tatlısu",
        "Av Dönemi": "Tüm yıl",
        "Yasak Dönem": "-",
        "Limit (cm)": "-",
        "Limit (adet/kg)": "Sınırsız"
    }
]

df_tatlisu = pd.DataFrame(tatlisu_baliklari)

with st.expander("🎣 Tatlısu Balıkları Av Takvimi ve Limitler"):
    st.table(df_tatlisu)

# 🌊 Deniz balıkları av takvimi ve limitleri
deniz_baliklari = [
    {"Tür": "Lüfer", "Tür (İng)": "Bluefish", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "15 Eyl - 15 Oca", "Yasak Dönem": "15 Oca - 14 Eyl", "Limit (cm)": "20 cm", "Limit (adet/kg)": "5 adet"},
    {"Tür": "Çinekop", "Tür (İng)": "Young Bluefish", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "15 Eyl - 15 Oca", "Yasak Dönem": "15 Oca - 14 Eyl", "Limit (cm)": "13 cm", "Limit (adet/kg)": "5 adet"},
    {"Tür": "Palamut", "Tür (İng)": "Bonito", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "15 Eyl - 15 Nis", "Yasak Dönem": "16 Nis - 14 Eyl", "Limit (cm)": "25 cm", "Limit (adet/kg)": "3 adet"},
    {"Tür": "Kofana", "Tür (İng)": "Large Bluefish", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "15 Eyl - 15 Oca", "Yasak Dönem": "15 Oca - 14 Eyl", "Limit (cm)": "25 cm", "Limit (adet/kg)": "2 adet"},
    {"Tür": "İstavrit", "Tür (İng)": "Horse Mackerel", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "Serbest", "Yasak Dönem": "-", "Limit (cm)": "13 cm", "Limit (adet/kg)": "Serbest"},
    {"Tür": "Hamsi", "Tür (İng)": "Anchovy", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "Serbest", "Yasak Dönem": "-", "Limit (cm)": "9 cm", "Limit (adet/kg)": "Serbest"},
    {"Tür": "Barbun", "Tür (İng)": "Red Mullet", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "Serbest", "Yasak Dönem": "-", "Limit (cm)": "13 cm", "Limit (adet/kg)": "Serbest"},
    {"Tür": "Mercan", "Tür (İng)": "Common Pandora", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "Serbest", "Yasak Dönem": "-", "Limit (cm)": "15 cm", "Limit (adet/kg)": "Serbest"},
    {"Tür": "Karagöz", "Tür (İng)": "Two-banded Seabream", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "Serbest", "Yasak Dönem": "-", "Limit (cm)": "18 cm", "Limit (adet/kg)": "Serbest"},
    {"Tür": "Levrek", "Tür (İng)": "Seabass", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "1 May - 28 Şub", "Yasak Dönem": "1 Mar - 30 Nis", "Limit (cm)": "25 cm", "Limit (adet/kg)": "3 adet"},
    {"Tür": "Kalkan", "Tür (İng)": "Turbot", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "1 Haz - 31 Mar", "Yasak Dönem": "1 Nisan - 31 May", "Limit (cm)": "45 cm", "Limit (adet/kg)": "1 adet"},
    {"Tür": "Orfoz / Lagos", "Tür (İng)": "Grouper", "Tatlısu/Deniz": "Deniz", "Av Dönemi": "1 Tem - 30 Nis", "Yasak Dönem": "1 May - 30 Haz", "Limit (cm)": "45 cm", "Limit (adet/kg)": "1 adet"},
]

df_deniz = pd.DataFrame(deniz_baliklari)

with st.expander("🌊 Deniz Balıkları Av Takvimi ve Limitler"):
    st.table(df_deniz)
