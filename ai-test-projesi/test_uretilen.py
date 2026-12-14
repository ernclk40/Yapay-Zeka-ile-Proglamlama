import unittest
from hedef import *

class TestSiparisTutariHesapla(unittest.TestCase):

    def test_normal_durum_kargo_ucretli(self):
        sonuc = siparis_tutari_hesapla(100.0, 5, 10.0)
        self.assertEqual(sonuc["ara_toplam"], 500.0)
        self.assertEqual(sonuc["indirim_tutari"], 50.0)
        self.assertEqual(sonuc["indirimli_tutar"], 450.0)
        self.assertEqual(sonuc["kargo_ucreti"], 50.0)
        self.assertEqual(sonuc["genel_toplam"], 500.0)

    def test_sinir_deger_kargo_ucretsiz(self):
        sonuc = siparis_tutari_hesapla(200.0, 5, 0.0)
        self.assertEqual(sonuc["ara_toplam"], 1000.0)
        self.assertEqual(sonuc["indirim_tutari"], 0.0)
        self.assertEqual(sonuc["indirimli_tutar"], 1000.0)
        self.assertEqual(sonuc["kargo_ucreti"], 0.0)
        self.assertEqual(sonuc["genel_toplam"], 1000.0)

    def test_sinir_deger_tam_alti_kargo_ucretli(self):
        sonuc = siparis_tutari_hesapla(99.9, 10, 0.0)
        self.assertEqual(sonuc["ara_toplam"], 999.0)
        self.assertEqual(sonuc["indirimli_tutar"], 999.0)
        self.assertEqual(sonuc["kargo_ucreti"], 50.0)
        self.assertEqual(sonuc["genel_toplam"], 1049.0)

    def test_hatali_girdi_birim_fiyat_sifir_ve_negatif(self):
        with self.assertRaises(ValueError):
            siparis_tutari_hesapla(0.0, 5, 10.0)
        with self.assertRaises(ValueError):
            siparis_tutari_hesapla(-10.0, 5, 10.0)

    def test_hatali_girdi_adet_sifir_ve_negatif(self):
        with self.assertRaises(ValueError):
            siparis_tutari_hesapla(100.0, 0, 0.0)
        with self.assertRaises(ValueError):
            siparis_tutari_hesapla(100.0, -3, 0.0)

    def test_gecersiz_oranlar(self):
        with self.assertRaises(ValueError):
            siparis_tutari_hesapla(100.0, 2, -0.1)
        with self.assertRaises(ValueError):
            siparis_tutari_hesapla(100.0, 2, 100.1)

    def test_ondalikli_degerler_ve_tipler(self):
        sonuc = siparis_tutari_hesapla(33.33, 3, 5.5)
        self.assertIn("genel_toplam", sonuc)
        with self.assertRaises(ValueError):
            siparis_tutari_hesapla("100", 2, 0.0)
        with self.assertRaises(ValueError):
            siparis_tutari_hesapla(100.0, 2.5, 0.0)
        with self.assertRaises(ValueError):
            siparis_tutari_hesapla(100.0, 2, "10")

    def test_buyuk_degerler(self):
        sonuc = siparis_tutari_hesapla(15000.0, 10, 20.0)
        self.assertEqual(sonuc["ara_toplam"], 150000.0)
        self.assertEqual(sonuc["indirim_tutari"], 30000.0)
        self.assertEqual(sonuc["indirimli_tutar"], 120000.0)
        self.assertEqual(sonuc["kargo_ucreti"], 0.0)
        self.assertEqual(sonuc["genel_toplam"], 120000.0)

if __name__ == "__main__":
    unittest.main()