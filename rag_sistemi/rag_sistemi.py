import re
import time
from datetime import datetime
from google import genai
from google.genai import types

SISTEM_BASLIGI = "YAPAY ZEKÂ DESTEKLİ KURUMSAL RAG BİLGİ SİSTEMİ"
BELGE_DOSYASI = "kutuphane_kurallari.txt"
LOG_DOSYASI = "rag_log.txt"
MODEL_ADI = "gemini-3.5-flash-lite"

# Test etmek için kendi API anahtarını buraya yaz (teslim/GitHub öncesi sil!)
GEMINI_API_ANAHTARI = "AQ.Ab8RN6LYjnG41J8shZZfPhxSK620tyoC-i2vtXudvvSs4RKc8Q"

BULUNAMADI_MESAJI = "Bu bilgi kurum belgesinde bulunmamaktadır."

SISTEM_KURALI = (
    "Sadece sana verilen bağlam parçalarındaki bilgilere dayanarak kısa ve net cevap ver. "
    "Bağlamda olmayan hiçbir bilgiyi tahmin etme veya genel bilginden ekleme. "
    "Cevap bağlamda yoksa tam olarak şu cümleyi yaz: "
    "Bu bilgi kurum belgesinde bulunmamaktadır."
)


def belgeyi_parcala(metin: str) -> list[str]:
    """Kurum belgesini satır satır anlamlı parçalara ayırır."""
    parcalar = []
    for satir in metin.splitlines():
        temiz_satir = satir.strip()
        if temiz_satir:
            parcalar.append(temiz_satir)
    return parcalar


def kelimelere_ayir(metin: str) -> list[str]:
    """Metni küçük harfe çevirir, noktalama işaretlerini temizler ve kelimelere böler."""
    kucuk = metin.replace("İ", "i").replace("I", "ı").lower()
    temiz = re.sub(r"[^a-zçğıöşü0-9]+", " ", kucuk)
    return [k for k in temiz.split() if len(k) > 1 or k.isdigit()]


def _kok_on_ek(kelime: str) -> str:
    """Türkçe ek farklılıklarını yakalamak için kısa kök/ön-ek üretir."""
    if kelime.isdigit() or len(kelime) <= 5:
        return kelime
    return kelime[:5]


def benzerlik_hesapla(soru: str, parca: str) -> float:
    """Soru ile belge parçası arasındaki ortak ve kök-benzeri kelimelere puan verir."""
    soru_kelimeler = kelimelere_ayir(soru)
    parca_kelimeler = kelimelere_ayir(parca)

    if not soru_kelimeler or not parca_kelimeler:
        return 0.0

    parca_set = set(parca_kelimeler)
    parca_kokler = {_kok_on_ek(k) for k in parca_kelimeler}

    puan = 0.0
    for kelime in soru_kelimeler:
        if kelime in parca_set:
            puan += 2.0
        elif _kok_on_ek(kelime) in parca_kokler:
            puan += 1.0

    return puan


def ilgili_parcalari_getir(soru: str, parcalar: list[str], en_fazla: int = 3) -> list[dict]:
    """Tüm parçaları puanlar, sıralar ve puanı 0'dan büyük en ilgili en fazla 3 parçayı seçer."""
    sonuclar = []
    for no, parca in enumerate(parcalar, start=1):
        puan = benzerlik_hesapla(soru, parca)
        if puan > 0:
            sonuclar.append({"no": no, "metin": parca, "puan": puan})

    sonuclar.sort(key=lambda x: x["puan"], reverse=True)
    return sonuclar[:en_fazla]


def geminiye_sor(soru: str, secilen_parcalar: list[dict], max_deneme: int = 3) -> str:
    """Seçilen bağlamı ve soruyu Gemini API'ye gönderir."""
    if not secilen_parcalar:
        return BULUNAMADI_MESAJI

    if not GEMINI_API_ANAHTARI or GEMINI_API_ANAHTARI == "BURAYA_API_ANAHTARINI_YAZ":
        raise ValueError("Lütfen GEMINI_API_ANAHTARI değişkenine kendi anahtarını yaz.")

    baglam = "\n".join(
        f"[Parça {item['no']}]: {item['metin']}" for item in secilen_parcalar
    )
    icerik = f"Bağlam:\n{baglam}\n\nSoru:\n{soru}"

    client = genai.Client(api_key=GEMINI_API_ANAHTARI.strip())

    for deneme in range(1, max_deneme + 1):
        try:
            yanit = client.models.generate_content(
                model=MODEL_ADI,
                contents=icerik,
                config=types.GenerateContentConfig(
                    system_instruction=SISTEM_KURALI,
                    temperature=0,
                ),
            )
            return (yanit.text or "").strip() or BULUNAMADI_MESAJI
        except Exception as hata:
            hata_str = str(hata)
            gecici_hata = any(kod in hata_str for kod in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED"))
            if gecici_hata and deneme < max_deneme:
                time.sleep(2 * deneme)
                continue
            raise


def sorguyu_kaydet(soru: str, cevap: str, secilen_parcalar: list[dict]) -> None:
    """Soru, cevap, kaynaklar ve tarih/saat bilgisini rag_log.txt dosyasına kaydeder."""
    tarih_saat = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    kaynak_str = (
        ", ".join(f"Parça {p['no']} (puan: {p['puan']})" for p in secilen_parcalar)
        if secilen_parcalar
        else "Yok"
    )

    with open(LOG_DOSYASI, "a", encoding="utf-8") as dosya:
        dosya.write(f"Tarih/Saat: {tarih_saat}\n")
        dosya.write(f"Soru: {soru}\n")
        dosya.write(f"Kaynaklar: {kaynak_str}\n")
        dosya.write(f"Cevap: {cevap}\n")
        dosya.write("-" * 50 + "\n")


def rag_sistemi_calistir() -> None:
    """Tüm RAG sürecini çalıştırır."""
    print(f"=== {SISTEM_BASLIGI} ===")
    print("Çıkmak için 'q' yazın.\n")

    try:
        with open(BELGE_DOSYASI, "r", encoding="utf-8") as f:
            metin = f.read()

        parcalar = belgeyi_parcala(metin)

        while True:
            soru = input("Soru: ").strip()
            if not soru:
                continue
            if soru.lower() == "q":
                print("Çıkış yapıldı.")
                break

            secilen = ilgili_parcalari_getir(soru, parcalar, en_fazla=3)

            print("\n" + SISTEM_BASLIGI)
            print(f"Soru: {soru}")
            print(f"Toplam Parça Sayısı: {len(parcalar)}")
            print("En İlgili Parçalar:")
            if secilen:
                for item in secilen:
                    print(f"  - Parça {item['no']} (Puan: {item['puan']}): {item['metin']}")
            else:
                print("  - İlgili parça bulunamadı.")

            try:
                cevap = geminiye_sor(soru, secilen)
            except Exception as e:
                hata_mesaji = f"API veya bağlantı hatası: {e}"
                print(f"Hata: {hata_mesaji}\n")
                sorguyu_kaydet(soru, hata_mesaji, secilen)
                continue

            print(f"Cevap: {cevap}")
            sorguyu_kaydet(soru, cevap, secilen)
            print("Kayıt durumu: rag_log.txt güncellendi.\n")

    except Exception as genel_hata:
        print(f"Sistem hatası: {genel_hata}")


if __name__ == "__main__":
    rag_sistemi_calistir()