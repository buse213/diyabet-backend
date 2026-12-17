# LSTM modelinin rapor için gerçek değerlendirme metriklerini hesaplar.
# train_lstm.py ile aynı sentetik veriyi (seed=42) üretir, veriyi zamana göre
# %80 eğitim / %20 test olarak ayırır, modeli eğitim kısmında eğitir ve
# test kısmında MAE / RMSE hesaplar. Çalışan modeli (lstm_model.pt) DEĞİŞTİRMEZ.
#
# Kullanım (reporting-service klasöründe):
#   pip install torch pandas scikit-learn matplotlib
#   python lstm_degerlendir.py

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.preprocessing import MinMaxScaler
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---- 1. train_lstm.py ile birebir aynı sentetik veri ----
np.random.seed(42)
toplam_kayit = 90 * 3
karbonhidratlar = np.random.randint(30, 100, toplam_kayit)
insulinler = np.round(karbonhidratlar / 12.0 + np.random.normal(0, 0.5, toplam_kayit), 1)
glikoz = np.zeros(toplam_kayit)
glikoz[0] = 110
for i in range(1, toplam_kayit):
    yeni = (glikoz[i-1] * 0.5) + (karbonhidratlar[i] * 0.8) - (insulinler[i] * 8) + np.random.normal(90, 10)
    glikoz[i] = np.clip(yeni, 70, 250)
df = pd.DataFrame({"karbonhidrat": karbonhidratlar, "insulin": insulinler, "glikoz": glikoz})

# ---- 2. Zamana göre ayırma (karıştırmadan) ----
PENCERE = 5
sinir = int(len(df) * 0.8)
scaler = MinMaxScaler().fit(df.iloc[:sinir])          # sadece eğitim verisiyle
veri = scaler.transform(df)

def diziler(bas, son):
    X, y = [], []
    for i in range(bas, son - PENCERE):
        X.append(veri[i:i+PENCERE]); y.append(veri[i+PENCERE, 2])
    return torch.tensor(np.array(X), dtype=torch.float32), torch.tensor(np.array(y), dtype=torch.float32).unsqueeze(1)

X_tr, y_tr = diziler(0, sinir)
X_te, y_te = diziler(sinir - PENCERE, len(df))

# ---- 3. Aynı mimari ve eğitim ayarları ----
class DiabetesLSTM(nn.Module):
    def __init__(self):
        super().__init__()
        self.lstm = nn.LSTM(input_size=3, hidden_size=16, batch_first=True)
        self.fc = nn.Linear(16, 1)
    def forward(self, x):
        out, _ = self.lstm(x)
        return self.fc(out[:, -1, :])

torch.manual_seed(42)
model = DiabetesLSTM()
opt = torch.optim.Adam(model.parameters(), lr=0.01)
kriter = nn.MSELoss()
egitim_kayip, test_kayip = [], []
for epoch in range(100):
    model.train(); opt.zero_grad()
    kayip = kriter(model(X_tr), y_tr); kayip.backward(); opt.step()
    model.eval()
    with torch.no_grad():
        test_kayip.append(kriter(model(X_te), y_te).item())
    egitim_kayip.append(kayip.item())

# ---- 4. mg/dL cinsinden metrikler ----
def mgdl(olcekli):
    d = np.zeros((len(olcekli), 3)); d[:, 2] = olcekli
    return scaler.inverse_transform(d)[:, 2]

with torch.no_grad():
    tahmin = mgdl(model(X_te).numpy().ravel())
gercek = mgdl(y_te.numpy().ravel())
onceki = mgdl(X_te[:, -1, 2].numpy())                  # basit karşılaştırma: "son değer aynı kalır"

mae = np.mean(np.abs(tahmin - gercek))
rmse = np.sqrt(np.mean((tahmin - gercek) ** 2))
mae_taban = np.mean(np.abs(onceki - gercek))
param = sum(p.numel() for p in model.parameters())

print("=" * 50)
print(f"Toplam kayıt          : {len(df)} (90 gün x 3 öğün)")
print(f"Eğitim / Test örneği  : {len(X_tr)} / {len(X_te)}")
print(f"Parametre sayısı      : {param}")
print(f"Son eğitim kaybı (MSE): {egitim_kayip[-1]:.4f}")
print(f"Son test kaybı (MSE)  : {test_kayip[-1]:.4f}")
print(f"Test MAE              : {mae:.2f} mg/dL")
print(f"Test RMSE             : {rmse:.2f} mg/dL")
print(f"Karşılaştırma MAE     : {mae_taban:.2f} mg/dL (son değeri tekrar eden model)")
print("=" * 50)

plt.figure(figsize=(8, 4.5))
plt.plot(range(1, 101), egitim_kayip, label="Eğitim kaybı")
plt.plot(range(1, 101), test_kayip, label="Test kaybı")
plt.xlabel("Epoch"); plt.ylabel("MSE (ölçeklenmiş)")
plt.title("LSTM Modeli Epoch Başına Kayıp")
plt.legend(); plt.grid(alpha=0.3); plt.tight_layout()
plt.savefig("kayip_egrisi.png", dpi=200)
print("kayip_egrisi.png kaydedildi.")