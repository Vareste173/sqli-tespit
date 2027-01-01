# SQLi Kalkanı — Makine Öğrenmesiyle SQL Injection Tespiti

Girilen sorguda SQL Injection olup olmadığını tahmin eden model, FastAPI servisi ve dört ekranlı web arayüzü.

Medine Gül Enser 02240224173 
Yazılım Mühendisliğindeki Gelişmeler 1

## Kurulum (Windows)
```
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
py -m uvicorn backend.main:app
```
Tarayıcıda http://127.0.0.1:8000 adresini açın.

`models/` içindeki modeller hazırdır. Yeniden eğitmek için: `py build_notebooks.py` (iki notebook'u çalıştırır).
Testler: `py -m tests.test_api`

## Klasörler
| Klasör | İçerik |
|---|---|
| data/ | Veri seti |
| notebooks/ | Veri analizi ve model geliştirme |
| sqli/ | Ortak ön işleme ve açıklama kuralları |
| backend/ | API servisi |
| frontend/ | Web arayüzü |
| models/ | Kayıtlı modeller ve metrikler |

## API
| Yöntem | Yol | Görev |
|---|---|---|
| POST | /api/analyze | Tam analiz: sonuç, güven, tehlike seviyesi, şüpheli unsurlar |
| POST | /api/quick-check | Yazarken hızlı ön değerlendirme |
| GET | /api/history | Geçmiş (`q`, `result=all/attack/safe`) |
| DELETE | /api/history | Geçmişi temizle |
| GET | /api/models | Model metrikleri |

## Veri kaynağı
`Modified_SQL_Dataset.csv` (Kaggle kaynaklı), alındığı kopya:
https://github.com/ankitkumarhello20/sql-injection-detection-using-Machine-Learning-Techniques

## Uyarı
Eğitim amaçlıdır. SQL Injection'a karşı asıl korunma parametreli sorgulardır.
