def siparis_tutari_hesapla(birim_fiyat: float, adet: int, indirim_orani: float = 0.0) -> dict:
    """
    Siparişin ara toplamını, indirimini, kargo ücretini ve genel toplamını hesaplar.
    Kurallar:
    - birim_fiyat <= 0 ise ValueError
    - adet <= 0 veya tam sayı değilse ValueError
    - indirim_orani < 0 veya > 100 ise ValueError
    - İndirimli tutar 1000 TL ve üzeriyse kargo ücretsiz (0 TL), altındaysa 50 TL.
    """
    if not isinstance(birim_fiyat, (int, float)) or isinstance(birim_fiyat, bool) or birim_fiyat <= 0:
        raise ValueError("Birim fiyat sıfırdan büyük bir sayı olmalıdır.")
    
    if not isinstance(adet, int) or isinstance(adet, bool) or adet <= 0:
        raise ValueError("Adet sıfırdan büyük bir tam sayı olmalıdır.")
        
    if not isinstance(indirim_orani, (int, float)) or isinstance(indirim_orani, bool) or not (0 <= indirim_orani <= 100):
        raise ValueError("İndirim oranı 0 ile 100 arasında olmalıdır.")

    ara_toplam = round(birim_fiyat * adet, 2)
    indirim_tutari = round(ara_toplam * (indirim_orani / 100.0), 2)
    indirimli_tutar = round(ara_toplam - indirim_tutari, 2)
    
    # Ücretsiz kargo eşiği: 1000 TL
    kargo_ucreti = 0.0 if indirimli_tutar >= 1000.0 else 50.0
    genel_toplam = round(indirimli_tutar + kargo_ucreti, 2)

    return {
        "ara_toplam": ara_toplam,
        "indirim_tutari": indirim_tutari,
        "indirimli_tutar": indirimli_tutar,
        "kargo_ucreti": kargo_ucreti,
        "genel_toplam": genel_toplam
    }
