# Diyabet Yönetim Sistemi – Arka Plan Servisleri (SOA)

Diyabet yönetim sisteminin **Servis Odaklı Mimari (SOA)** ile geliştirilmiş arka planıdır.
Birbirinden bağımsız çalışan servisler Render üzerinde barındırılır; veriler Aiven üzerindeki MySQL veri tabanında tutulur.

> Bu proje, Manisa Celal Bayar Üniversitesi Yazılım Mühendisliği bölümü bitirme tezi kapsamında geliştirilmiştir.
> Mobil uygulama: [diyabet-mobil](https://github.com/buse213/diyabet-mobil)

## Mimari

```
                     ┌──────────────────────────┐
 Mobil Uygulama ───▶ │   API Gateway (:3000)     │
 (React Native)      └────────────┬─────────────┘
                                  │
          ┌───────────────────────┼────────────────────────┐
          ▼                                                 ▼
┌──────────────────────┐                     ┌──────────────────────────┐
│ Görüntü Servisi      │                     │ Raporlama Servisi        │
│ (:3001)              │                     │ (:3003)                  │
│ ResNet18 ONNX        │                     │ Kimlik, profil, geçmiş,  │
│ + Gemini Vision      │                     │ şifre sıfırlama          │
└──────────────────────┘                     └─────┬──────────────┬─────┘
                                                   │              │
                                                   ▼              ▼
                                       ┌──────────────────┐ ┌──────────────┐
                                       │ LSTM Tahmin      │ │ MySQL        │
                                       │ Servisi (Flask)  │ │ (Aiven)      │
                                       └──────────────────┘ └──────────────┘
```

![Sistem mimarisi](docs/mimari.png)

| Servis | Klasör | Teknoloji | Görevi |
|---|---|---|---|
| API Gateway | `api-gateway/` | Node.js, Express, Axios, Multer | Mobil uygulamanın tek giriş noktası; istekleri ilgili servise yönlendirir |
| Görüntü Servisi | `image-service/` | Node.js + Python (ONNX Runtime), Google Gemini | Fotoğraftan besin tanıma, sesli komut metnini ayrıştırma |
| Raporlama Servisi | `reporting-service/` | Node.js, Express, mysql2 | Kullanıcı, profil (ICR/ISF), öğün geçmişi, sık tüketilenler, şifre sıfırlama |
| LSTM Tahmin Servisi | `reporting-service/predict_lstm.py` | Python, Flask, PyTorch | Kan şekeri tahmini ve insülin dozu önerisi |
| Analiz Servisi | `analysis-service/` | Node.js | İleride kullanılmak üzere ayrılmış servis |

## Yapay Zekâ Modelleri

- **Besin sınıflandırma:** Food-101 veri setinden 15 sınıfla, PyTorch'ta transfer öğrenmeyle eğitilmiş **ResNet18** (test doğruluğu %86,77). Model ONNX formatına çevrilmiştir (`image-service/diyabet_modeli_resnet18 (1).onnx`).
- **Hibrit karar:** Model güveni ≥ 0,85 ise yerel karbonhidrat tablosu, değilse **Google Gemini Vision** kullanılır.
- **Kan şekeri tahmini:** Son 5 öğünün karbonhidrat, insülin ve kan şekeri değerlerini işleyen **LSTM** (16 gizli birim, 1.361 parametre). 90 günlük sentetik veriyle eğitilmiştir (test MAE 9,39 mg/dL).
  - Eğitim: `reporting-service/train_lstm.py`
  - Değerlendirme: `reporting-service/lstm_degerlendir.py`
  - Model dosyaları: `lstm_model.pt`, `scaler.pkl`
![CNN ve LSTM entegrasyon akışı](docs/hibrit-akis.png)

**Canlı sistemden örnek:** pizza yerel modelle (güven %99,45), magnolia tatlısı Gemini ile (güven %60,50) tanınmıştır.

![Render servis kayıtları](docs/render-kayitlari.png)

**LSTM modelinin test verisindeki tahminleri:**

![LSTM tahmin grafiği](docs/lstm-tahmin.png)

- **Doz formülü:** `Doz = Karb / ICR + max(0, (Tahmin − 120) / ISF)` (varsayılan ICR = 15, ISF = 50)

## API Uç Noktaları (API Gateway)

| Uç nokta | Metot | Yönlendirildiği servis | Görevi |
|---|---|---|---|
| `/kayit` | POST | Raporlama | Yeni kullanıcı kaydı |
| `/giris` | POST | Raporlama | Kullanıcı girişi |
| `/profil-guncelle` | POST | Raporlama | Yaş, kilo, ICR, ISF, maksimum doz güncelleme |
| `/sifremi-unuttum` | POST | Raporlama | Şifre sıfırlama e-postası gönderme |
| `/sifre-sifirla` | GET | Raporlama | Şifre sıfırlama formu |
| `/sifre-guncelle` | POST | Raporlama | Yeni şifreyi kaydetme |
| `/isleme` | POST | Görüntü | Öğün fotoğrafının analizi |
| `/sesli-analiz` | POST | Görüntü | Sesli komut metninin ayrıştırılması |
| `/kaydet` | POST | Raporlama | Öğün / doz kaydı |
| `/gecmis` | GET | Raporlama | Geçmiş kayıtlar |
| `/api/sik-tuketilenler` | GET | Raporlama | En sık tüketilen 5 besin |
| `/insulin-tahmini` | POST | Raporlama → LSTM | Kan şekeri tahmini ve doz önerisi |

## Veri Tabanı

![Veri tabanı ilişkisel diyagramı](docs/veritabani.png)

## Güvenlik

- Parolalar Node.js `crypto.scrypt` ve 16 baytlık rastgele tuz ile özetlenir; doğrulamada `timingSafeEqual` kullanılır.
- Tüm SQL sorguları parametrelidir (SQL Injection koruması).
- Şifre sıfırlama için 32 baytlık, 1 saat geçerli tek kullanımlık token üretilir; e-posta Brevo API ile HTTPS üzerinden gönderilir.
- Veri tabanı bağlantıları `mysql2` bağlantı havuzu ile yönetilir (en fazla 10 bağlantı).

## Ortam Değişkenleri

Gizli bilgiler koda yazılmaz; her servis için `.env` dosyasında veya Render panelinde tanımlanır.

| Değişken | Kullanan servis | Açıklama |
|---|---|---|
| `PORT` | Tümü | Servisin dinleyeceği port |
| `IMAGE_SERVICE_URL` | API Gateway | Görüntü Servisi adresi (varsayılan `http://localhost:3001`) |
| `REPORTING_SERVICE_URL` | API Gateway | Raporlama Servisi adresi (varsayılan `http://localhost:3003`) |
| `GEMINI_API_KEY` | Görüntü Servisi | Google Gemini API anahtarı |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Raporlama Servisi | MySQL (Aiven) bağlantı bilgileri |
| `BREVO_API_KEY` | Raporlama Servisi | Brevo e-posta API anahtarı |
| `EMAIL_USER` | Raporlama Servisi | Şifre sıfırlama e-postalarının gönderen adresi |

## Yerel Kurulum

Gereksinimler: Node.js 18+, Python 3.10+ ve bir MySQL veri tabanı.

```bash
git clone https://github.com/buse213/diyabet-backend.git
cd diyabet-backend
npm install

# Python bağımlılıkları
pip install -r image-service/requirements.txt
pip install -r reporting-service/requirements.txt

# Veri tabanı tablolarını oluşturma ve örnek besin verisini yükleme
node tablo_kur.js
node db_doldur.js
```

Her servisi ayrı bir terminalde başlatın:

```bash
node api-gateway/server.js          # :3000
node image-service/server.js        # :3001
node reporting-service/server.js    # :3003
python reporting-service/predict_lstm.py   # :5000
```

> Raporlama Servisi, LSTM servisine Render üzerindeki adresiyle (`https://lstm-api-service.onrender.com/predict`) bağlanır. LSTM'i yerelde denemek için bu adresi `reporting-service/server.js` içinde `http://localhost:5000/predict` olarak değiştirin.

## Dağıtım

Servisler Render üzerinde ayrı ayrı web servisi olarak çalışır, veri tabanı Aiven Cloud üzerindedir.
Ücretsiz planda servisler bir süre kullanılmayınca uyku moduna geçer; ilk istek 30–60 saniye gecikebilir.

## Geliştirici

**Busenur Çam** – [github.com/buse213](https://github.com/buse213)
Danışman: Doç. Dr. Yusuf Özçevik
