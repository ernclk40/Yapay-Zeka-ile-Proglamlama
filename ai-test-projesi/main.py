import os
import re
import sys
import ast
import subprocess
from datetime import datetime

try:
    from google import genai
    from google.genai import types
except ImportError:
    print("[HATA] 'google-genai' kütüphanesi yüklü değil. Kurmak için: pip install google-genai")
    sys.exit(1)

# API anahtarı ortam değişkeninden (GEMINI_API_KEY) veya boşsa aşağıdaki alandan okunur
GEMINI_API_KEY = "AQ.Ab8RN6L6xawavKFpFCBrzWkGWZAIkRIWbDH61eHLQNJx9AE2Ug"
GEMINI_MODEL = "gemini-3.5-flash-lite"

# Terminal renk kodları
RENK_YESIL = "\033[92m"
RENK_SARI = "\033[93m"
RENK_KIRMIZI = "\033[91m"
RENK_MAVI = "\033[94m"
RENK_KALIN = "\033[1m"
RENK_SIFIRLA = "\033[0m"

durum = {
    "hedef_dosya": "hedef.py",
    "test_dosyasi": "test_uretilen.py",
    "rapor_dosyasi": "rapor.txt",
    "kaynak_kod": None,
    "sozdizimi_gecerli": False,
    "uretilen_test_kodu": None,
    "test_kaydedildi": False,
    "test_ciktisi": None,
    "test_analizi": None,
    "ai_hata_analizi": None
}


def durum_yazdir(etiket: str, mesaj: str):
    """Durum etiketlerini renkli ve düzenli biçimde ekrana basar."""
    renkler = {
        "OK": RENK_YESIL,
        "UYARI": RENK_SARI,
        "HATA": RENK_KIRMIZI,
        "AI": RENK_MAVI,
        "BİLGİ": RENK_KALIN
    }
    renk = renkler.get(etiket, RENK_SIFIRLA)
    print(f"{renk}[{etiket}]{RENK_SIFIRLA} {mesaj}")


def baslik_yaz():
    """Program başlığını ve menüyü düzenli biçimde gösterir."""
    print("\n" + "=" * 60)
    print(f"{RENK_KALIN}   YAPAY ZEKÂ DESTEKLİ OTOMATİK BİRİM TEST & HATA ANALİZİ{RENK_SIFIRLA}")
    print(f"   Motor: {RENK_MAVI}Google Gemini ({GEMINI_MODEL}){RENK_SIFIRLA} | Hedef: {RENK_MAVI}{durum['hedef_dosya']}{RENK_SIFIRLA}")
    print("=" * 60)
    print("1 - Kaynak kodu göster")
    print("2 - Kaynak kodu sözdizimi kontrolü yap")
    print("3 - Yapay zekâ ile test üret")
    print("4 - Üretilen testleri göster")
    print("5 - Testleri çalıştır")
    print("6 - Test sonuçlarını analiz et")
    print("7 - Yapay zekâ ile hata analizi yap")
    print("8 - Rapor oluştur / göster")
    print("9 - Tüm işlemleri sırayla otomatik çalıştır")
    print("10 - Hedef Python dosyasını seç / değiştir")
    print("0 - Çıkış")
    print("-" * 60)


def hedef_dosya_sec():
    """Klasördeki .py dosyalarını listeler ve kullanıcının seçim yapmasını sağlar."""
    py_dosyalari = [
        f for f in os.listdir(".")
        if f.endswith(".py") and f not in ("main.py", durum["test_dosyasi"])
    ]
    if not py_dosyalari:
        durum_yazdir("UYARI", "Klasörde seçilebilecek başka .py dosyası bulunamadı.")
        dosya_adi = input("Dosya adını manuel girin (ör. hedef.py): ").strip()
    else:
        print("\nKlasördeki Python Dosyaları:")
        for idx, dosya in enumerate(py_dosyalari, 1):
            print(f"  {idx}. {dosya}")
        secim = input("Dosya numarasını seçin veya dosya adını yazın: ").strip()
        if secim.isdigit() and 1 <= int(secim) <= len(py_dosyalari):
            dosya_adi = py_dosyalari[int(secim) - 1]
        else:
            dosya_adi = secim

    if dosya_adi:
        durum["hedef_dosya"] = dosya_adi
        durum["kaynak_kod"] = None
        durum["sozdizimi_gecerli"] = False
        durum["uretilen_test_kodu"] = None
        durum["test_kaydedildi"] = False
        durum["test_ciktisi"] = None
        durum["test_analizi"] = None
        durum["ai_hata_analizi"] = None
        durum_yazdir("OK", f"Hedef dosya '{dosya_adi}' olarak ayarlandı.")


def kaynak_kodu_oku(dosya_yolu: str = None) -> str | None:
    """Hedef dosyayı UTF-8 ile güvenli biçimde okur."""
    if dosya_yolu is None:
        dosya_yolu = durum["hedef_dosya"]

    if not os.path.exists(dosya_yolu):
        durum_yazdir("HATA", f"'{dosya_yolu}' dosyası bulunamadı!")
        return None

    try:
        with open(dosya_yolu, "r", encoding="utf-8") as f:
            icerik = f.read()
        if not icerik.strip():
            durum_yazdir("UYARI", f"'{dosya_yolu}' dosyasının içi boş.")
            return None
        durum["kaynak_kod"] = icerik
        return icerik
    except Exception as e:
        durum_yazdir("HATA", f"Dosya okuma hatası: {e}")
        return None


def kod_kontrol(kod: str, sessiz: bool = False) -> bool:
    """ast.parse() ile Python sözdizimini kontrol eder."""
    if not kod:
        if not sessiz:
            durum_yazdir("HATA", "Kontrol edilecek kod bulunamadı.")
        return False
    try:
        ast.parse(kod)
        if not sessiz:
            durum_yazdir("OK", "Python sözdizimi geçerli (SyntaxError yok).")
        return True
    except SyntaxError as e:
        if not sessiz:
            durum_yazdir(
                "HATA",
                f"Sözdizimi Hatası (SyntaxError) -> Satır {e.lineno}: {e.msg}"
            )
        return False


def _markdown_temizle(metin: str) -> str:
    """AI yanıtında olası ```python ... ``` bloklarını temizler."""
    metin = metin.strip()
    if metin.startswith("```"):
        satirlar = metin.splitlines()
        if satirlar[0].startswith("```"):
            satirlar = satirlar[1:]
        if satirlar and satirlar[-1].strip() == "```":
            satirlar = satirlar[:-1]
        metin = "\n".join(satirlar).strip()
    return metin


def _gemini_istemcisi_al():
    """Ortam değişkenindeki veya kod içindeki GEMINI_API_KEY ile istemci oluşturur."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip() or GEMINI_API_KEY.strip()
    if not api_key:
        durum_yazdir("HATA", "GEMINI_API_KEY tanımlı değil! Ortam değişkeni olarak ayarlayın.")
        return None
    return genai.Client(api_key=api_key)


def test_kodu_uret(kaynak_kod: str, modul_adi: str) -> str | None:
    """Kaynak kodu Gemini'ye göndererek unittest kodu üretir. Bozuksa 1 kez düzeltme ister."""
    if not kod_kontrol(kaynak_kod, sessiz=True):
        durum_yazdir("HATA", "Sözdizimi hatalı kaynak kod yapay zekâya gönderilmez!")
        return None

    client = _gemini_istemcisi_al()
    if not client:
        return None

    sistem_mesaji = (
        "Sen kıdemli bir Python QA Test Otomasyon Mühendisisin. "
        "Sana verilen Python kaynak kodu için Python standart 'unittest' kütüphanesini kullanan "
        "kapsamlı birim testleri yazmalısın.\n"
        "KURALLAR:\n"
        "1. Yanıtında KESİNLİKLE açıklama, yorum paragrafı veya Markdown kod bloğu (```python) kullanma. "
        "Doğrudan çalıştırılabilir saf Python kodu döndür.\n"
        "2. En az 8 anlamlı test metodu (def test_...) yaz.\n"
        "3. Şu test senaryolarını mutlaka kapsa: normal durumlar, sınır değerler (0, 100, eşik değerler), "
        "hatalı girdiler (negatif sayılar, sıfır adet, yanlış tipler), geçersiz oranlar, ondalıklı (float) değerler, "
        "istisna testleri (assertRaises(ValueError)), kargo eşiği kuralları ve büyük değerler.\n"
        f"4. Test edilecek fonksiyonları 'from {modul_adi} import *' şeklinde içe aktar.\n"
        "5. Dosya sonuna 'if __name__ == \"__main__\": unittest.main()' ekle."
    )

    kullanici_mesaji = f"Aşağıdaki '{modul_adi}.py' kaynak kodu için unittest test dosyası üret:\n\n{kaynak_kod}"

    durum_yazdir("AI", "Gemini birim testlerini üretiyor, lütfen bekleyin...")
    try:
        cevap = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=kullanici_mesaji,
            config=types.GenerateContentConfig(
                system_instruction=sistem_mesaji,
                temperature=0.2
            )
        )
        uretilen_kod = _markdown_temizle(cevap.text or "")

        if not kod_kontrol(uretilen_kod, sessiz=True):
            durum_yazdir("UYARI", "Gemini bozuk sözdizimli test kodu üretti. Otomatik düzeltme isteniyor...")
            duzeltme_istegi = (
                f"{kullanici_mesaji}\n\n"
                f"Önceki ürettiğin kod:\n{uretilen_kod}\n\n"
                "Ürettiğin kodda SyntaxError var. Sadece hatasız, doğrudan çalışabilir Python kodu döndür."
            )
            duzeltme_cevap = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=duzeltme_istegi,
                config=types.GenerateContentConfig(
                    system_instruction=sistem_mesaji,
                    temperature=0.1
                )
            )
            uretilen_kod = _markdown_temizle(duzeltme_cevap.text or "")
            if not kod_kontrol(uretilen_kod, sessiz=True):
                durum_yazdir("HATA", "Gemini düzeltme sonrası da geçerli Python kodu üretemedi.")
                return None

        durum["uretilen_test_kodu"] = uretilen_kod
        durum_yazdir("OK", "Birim test kodu başarıyla üretildi ve sözdizimi doğrulandı.")
        return uretilen_kod

    except Exception as e:
        durum_yazdir("HATA", f"Gemini API bağlantı/işlem hatası: {e}")
        return None


def test_dosyasini_kaydet(test_kodu: str, dosya_adi: str = None) -> bool:
    """Üretilen kodu test_uretilen.py dosyasına kaydeder ve boş olmadığını doğrular."""
    if dosya_adi is None:
        dosya_adi = durum["test_dosyasi"]

    if not test_kodu or not test_kodu.strip():
        durum_yazdir("HATA", "Kaydedilecek test kodu boş! İşlem durduruldu.")
        return False

    try:
        with open(dosya_adi, "w", encoding="utf-8") as f:
            f.write(test_kodu)

        if os.path.exists(dosya_adi) and os.path.getsize(dosya_adi) > 0:
            durum["test_kaydedildi"] = True
            durum_yazdir("OK", f"Testler '{dosya_adi}' dosyasına kaydedildi.")
            return True
        else:
            durum_yazdir("HATA", f"'{dosya_adi}' dosyası boş oluşturuldu.")
            return False
    except Exception as e:
        durum_yazdir("HATA", f"Test dosyası kaydedilemedi: {e}")
        return False


def testleri_calistir(dosya_adi: str = None) -> dict | None:
    """Testleri subprocess aracılığıyla otomatik çalıştırır ve stdout/stderr yakalar."""
    if dosya_adi is None:
        dosya_adi = durum["test_dosyasi"]

    if not os.path.exists(dosya_adi) or os.path.getsize(dosya_adi) == 0:
        durum_yazdir("HATA", f"'{dosya_adi}' bulunamadı veya boş. Önce test üretip kaydedin.")
        return None

    durum_yazdir("BİLGİ", f"'{dosya_adi}' subprocess ile çalıştırılıyor...")
    try:
        sonuc = subprocess.run(
            [sys.executable, "-m", "unittest", "-v", dosya_adi],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        cikti_verisi = {
            "returncode": sonuc.returncode,
            "stdout": sonuc.stdout,
            "stderr": sonuc.stderr
        }
        durum["test_ciktisi"] = cikti_verisi

        print("\n--- TEST ÇALIŞTIRMA ÇIKTISI ---")
        if sonuc.stdout:
            print(sonuc.stdout.strip())
        if sonuc.stderr:
            print(sonuc.stderr.strip())
        print("-------------------------------")

        if sonuc.returncode == 0:
            durum_yazdir("OK", "Tüm testler başarıyla geçti (returncode=0).")
        else:
            durum_yazdir("UYARI", f"Bazı testler başarısız oldu veya hata verdi (returncode={sonuc.returncode}).")

        return cikti_verisi
    except Exception as e:
        durum_yazdir("HATA", f"Test çalıştırma sürecinde hata: {e}")
        return None


def test_sonucu_analiz_et(cikti_verisi: dict) -> dict | None:
    """Başarılı, başarısız ve hata veren test sayılarını ayrı ayrı çıkarır."""
    if not cikti_verisi:
        durum_yazdir("HATA", "Analiz edilecek test çıktısı yok.")
        return None

    birlesik_cikti = (cikti_verisi.get("stdout", "") + "\n" + cikti_verisi.get("stderr", ""))

    ran_eslesme = re.search(r"Ran (\d+) tests?", birlesik_cikti)
    toplam = int(ran_eslesme.group(1)) if ran_eslesme else 0

    fail_eslesme = re.search(r"failures=(\d+)", birlesik_cikti)
    err_eslesme = re.search(r"errors=(\d+)", birlesik_cikti)

    basarisiz = int(fail_eslesme.group(1)) if fail_eslesme else 0
    hatali = int(err_eslesme.group(1)) if err_eslesme else 0
    basarili = max(0, toplam - basarisiz - hatali)

    ozet_metin = f"{toplam} testin {basarili}'i geçti, {basarisiz}'i başarısız, {hatali}'i hatalı."
    analiz = {
        "toplam": toplam,
        "basarili": basarili,
        "basarisiz": basarisiz,
        "hatali": hatali,
        "returncode": cikti_verisi.get("returncode", -1),
        "ozet": ozet_metin
    }
    durum["test_analizi"] = analiz

    durum_yazdir("BİLGİ", f"Test Özeti: {ozet_metin}")
    return analiz


def hata_analizi(kaynak_kod: str, test_kodu: str, cikti_verisi: dict) -> str | None:
    """Başarısız test çıktısını kaynak kodla birlikte Gemini'ye gönderip açıklama ister."""
    if not cikti_verisi:
        durum_yazdir("HATA", "Önce testleri çalıştırmalısınız.")
        return None

    if cikti_verisi.get("returncode") == 0:
        mesaj = "Tüm testler başarılı geçtiği için hata analizi gerekmiyor."
        durum["ai_hata_analizi"] = mesaj
        durum_yazdir("OK", mesaj)
        return mesaj

    client = _gemini_istemcisi_al()
    if not client:
        return None

    hata_loglari = (cikti_verisi.get("stdout", "") + "\n" + cikti_verisi.get("stderr", "")).strip()

    sistem_mesaji = (
        "Sen uzman bir yazılım geliştirme ve test mühendisisin. "
        "Başarısız olan birim test çıktısını, kaynak kodu ve test kodunu inceleyerek Türkçe analiz yap.\n"
        "Yanıtında şu sorulara net cevap ver:\n"
        "1. Hangi testler neden başarısız oldu?\n"
        "2. Hata kaynak kodda mı (bug), yoksa üretilen test kodunda mı (yanlış beklenti)?\n"
        "3. Sorunu çözmek için somut düzeltme önerisi nedir?"
    )

    kullanici_mesaji = (
        f"--- KAYNAK KOD ({durum['hedef_dosya']}) ---\n{kaynak_kod}\n\n"
        f"--- TEST KODU ({durum['test_dosyasi']}) ---\n{test_kodu}\n\n"
        f"--- TEST ÇIKTISI ---\n{hata_loglari}"
    )

    durum_yazdir("AI", "Gemini başarısız testleri analiz ediyor...")
    try:
        cevap = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=kullanici_mesaji,
            config=types.GenerateContentConfig(
                system_instruction=sistem_mesaji,
                temperature=0.3
            )
        )
        analiz_metni = (cevap.text or "").strip()
        durum["ai_hata_analizi"] = analiz_metni
        print("\n--- YAPAY ZEKÂ HATA ANALİZİ ---")
        print(analiz_metni)
        print("-------------------------------")
        durum_yazdir("OK", "Yapay zekâ hata analizi tamamlandı.")
        return analiz_metni
    except Exception as e:
        durum_yazdir("HATA", f"Hata analizi sırasında Gemini API hatası: {e}")
        return None


def rapor_olustur(dosya_adi: str = None):
    """Test sonuçlarını ve AI analizini önceki içeriği ezmeden rapor.txt dosyasına ekler."""
    if dosya_adi is None:
        dosya_adi = durum["rapor_dosyasi"]

    if not durum["test_analizi"]:
        durum_yazdir("UYARI", "Rapor oluşturmak için önce testleri çalıştırıp analiz etmelisiniz.")
        return

    zaman_damgasi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    analiz = durum["test_analizi"]
    ai_yorumu = durum["ai_hata_analizi"] or "Hata analizi çalıştırılmadı veya tüm testler geçti."
    ham_cikti = (
        durum["test_ciktisi"].get("stderr", "") or durum["test_ciktisi"].get("stdout", "")
        if durum["test_ciktisi"] else ""
    ).strip()

    rapor_blogu = (
        "\n" + "=" * 70 + "\n"
        f"ÇALIŞTIRMA TARİH / SAAT : {zaman_damgasi}\n"
        f"TEST EDİLEN DOSYA      : {durum['hedef_dosya']}\n"
        f"ÖZET SONUÇ             : {analiz['ozet']}\n"
        f"DETAY                  : Toplam={analiz['toplam']}, Başarılı={analiz['basarili']}, "
        f"Başarısız={analiz['basarisiz']}, Hatalı={analiz['hatali']} (returncode={analiz['returncode']})\n"
        + "-" * 70 + "\n"
        "TEST ÇALIŞTIRMA ÇIKTISI:\n"
        f"{ham_cikti}\n"
        + "-" * 70 + "\n"
        "YAPAY ZEKÂ HATA DEĞERLENDİRMESİ:\n"
        f"{ai_yorumu}\n"
        + "=" * 70 + "\n"
    )

    try:
        with open(dosya_adi, "a", encoding="utf-8") as f:
            f.write(rapor_blogu)
        durum_yazdir("OK", f"Rapor '{dosya_adi}' dosyasına eklendi.")
        print(rapor_blogu)
    except Exception as e:
        durum_yazdir("HATA", f"Rapor yazma hatası: {e}")


def tum_islemleri_calistir():
    """9 numaralı seçenek: Tüm aşamaları sırayla ve güvenli biçimde otomatik çalıştırır."""
    print(f"\n{RENK_KALIN}[AŞAMA 1] {durum['hedef_dosya']} okunuyor...{RENK_SIFIRLA}")
    kod = kaynak_kodu_oku()
    if not kod:
        durum_yazdir("HATA", "Kaynak kod okunamadığı için otomasyon durduruldu.")
        return
    durum_yazdir("OK", "Kaynak kod başarıyla okundu.")

    print(f"\n{RENK_KALIN}[AŞAMA 2] Python sözdizimi kontrol ediliyor...{RENK_SIFIRLA}")
    if not kod_kontrol(kod):
        durum_yazdir("HATA", "Sözdizimi hatası nedeniyle sonraki aşamalar durduruldu.")
        return
    durum["sozdizimi_gecerli"] = True

    print(f"\n{RENK_KALIN}[AŞAMA 3] Yapay zekâ testleri üretiyor...{RENK_SIFIRLA}")
    modul_adi = os.path.splitext(os.path.basename(durum["hedef_dosya"]))[0]
    test_kodu = test_kodu_uret(kod, modul_adi)
    if not test_kodu:
        durum_yazdir("HATA", "Test kodu üretilemediği için sonraki aşamalar durduruldu.")
        return

    print(f"\n{RENK_KALIN}[AŞAMA 4] {durum['test_dosyasi']} kaydediliyor...{RENK_SIFIRLA}")
    if not test_dosyasini_kaydet(test_kodu):
        durum_yazdir("HATA", "Test dosyası kaydedilemediği için sonraki aşamalar durduruldu.")
        return

    print(f"\n{RENK_KALIN}[AŞAMA 5] Testler çalıştırılıyor...{RENK_SIFIRLA}")
    cikti = testleri_calistir()
    if not cikti:
        return

    print(f"\n{RENK_KALIN}[AŞAMA 6] Test sonuçları analiz ediliyor...{RENK_SIFIRLA}")
    analiz = test_sonucu_analiz_et(cikti)

    print(f"\n{RENK_KALIN}[AŞAMA 7] Yapay zekâ hata analizi değerlendiriliyor...{RENK_SIFIRLA}")
    if analiz and analiz["returncode"] != 0:
        hata_analizi(kod, test_kodu, cikti)
    else:
        durum["ai_hata_analizi"] = "Tüm testler başarılı geçti; hata bulunmadı."
        durum_yazdir("OK", "Tüm testler geçtiği için ek hata analizine gerek duyulmadı.")

    print(f"\n{RENK_KALIN}[AŞAMA 8] {durum['rapor_dosyasi']} oluşturuluyor...{RENK_SIFIRLA}")
    rapor_olustur()


def menu():
    """Uygulamanın menü akışını ve kullanıcı seçimlerini yönetir."""
    while True:
        baslik_yaz()
        secim = input("Seçiminiz (0-10): ").strip()

        if secim == "1":
            kod = kaynak_kodu_oku()
            if kod:
                print(f"\n--- {durum['hedef_dosya']} İÇERİĞİ ---")
                print(kod)
                print("-" * 40)

        elif secim == "2":
            kod = durum["kaynak_kod"] or kaynak_kodu_oku()
            if kod:
                durum["sozdizimi_gecerli"] = kod_kontrol(kod)

        elif secim == "3":
            kod = durum["kaynak_kod"] or kaynak_kodu_oku()
            if not kod:
                continue
            if not kod_kontrol(kod, sessiz=True):
                durum_yazdir("UYARI", "Önce kaynak kodun sözdizimi hatasını düzeltmelisiniz!")
                kod_kontrol(kod)
                continue
            modul_adi = os.path.splitext(os.path.basename(durum["hedef_dosya"]))[0]
            test_kodu = test_kodu_uret(kod, modul_adi)
            if test_kodu:
                test_dosyasini_kaydet(test_kodu)

        elif secim == "4":
            if durum["uretilen_test_kodu"]:
                print(f"\n--- {durum['test_dosyasi']} İÇERİĞİ ---")
                print(durum["uretilen_test_kodu"])
                print("-" * 40)
            elif os.path.exists(durum["test_dosyasi"]):
                with open(durum["test_dosyasi"], "r", encoding="utf-8") as f:
                    print(f.read())
            else:
                durum_yazdir("UYARI", "Henüz üretilmiş bir test dosyası yok. Önce 3 numaralı seçeneği çalıştırın.")

        elif secim == "5":
            if not os.path.exists(durum["test_dosyasi"]):
                durum_yazdir("UYARI", "Önce yapay zekâ ile test üretmelisiniz (Seçenek 3).")
                continue
            testleri_calistir()

        elif secim == "6":
            if not durum["test_ciktisi"]:
                durum_yazdir("UYARI", "Önce testleri çalıştırmalısınız (Seçenek 5).")
                continue
            test_sonucu_analiz_et(durum["test_ciktisi"])

        elif secim == "7":
            if not durum["test_ciktisi"]:
                durum_yazdir("UYARI", "Önce testleri çalıştırmalısınız (Seçenek 5).")
                continue
            kod = durum["kaynak_kod"] or kaynak_kodu_oku()
            test_kodu = durum["uretilen_test_kodu"]
            if not test_kodu and os.path.exists(durum["test_dosyasi"]):
                with open(durum["test_dosyasi"], "r", encoding="utf-8") as f:
                    test_kodu = f.read()
            hata_analizi(kod, test_kodu, durum["test_ciktisi"])

        elif secim == "8":
            if not durum["test_ciktisi"]:
                durum_yazdir("UYARI", "Rapor oluşturmak için önce testleri çalıştırın (Seçenek 5).")
                continue
            if not durum["test_analizi"]:
                test_sonucu_analiz_et(durum["test_ciktisi"])
            rapor_olustur()

        elif secim == "9":
            tum_islemleri_calistir()

        elif secim == "10":
            hedef_dosya_sec()

        elif secim == "0":
            durum_yazdir("BİLGİ", "Programdan çıkılıyor. İyi çalışmalar!")
            break

        else:
            durum_yazdir("UYARI", "Geçersiz seçim! Lütfen menüdeki numaralardan birini girin.")


def main():
    menu()


if __name__ == "__main__":
    main()
