"""Açıklanabilirlik için kural tabanlı şüpheli unsur taraması.
Kurallar modelin kararını vermez; kullanıcıya NEYİN şüpheli göründüğünü anlatır."""
import re

# (ad, düzenli ifade, ağırlık 1-4, açıklama)
RULES = [
    ("Yığılmış sorgu", r";\s*(drop|delete|insert|update|alter|create|truncate|exec|shutdown)\b", 4,
     "Noktalı virgülden sonra ikinci bir yıkıcı komut çalıştırılmak isteniyor"),
    ("Sistem komutu", r"\b(xp_cmdshell|load_file|into\s+(out|dump)file)\b", 4,
     "Dosya sistemi veya işletim sistemi erişimi"),
    ("UNION sorgusu", r"\bunion\b(\s+all)?\s+\bselect\b", 3, "Başka tablodan veri çekme girişimi"),
    ("Zaman tabanlı", r"\b(sleep|benchmark|pg_sleep)\s*\(|\bwaitfor\s+delay\b", 3,
     "Gecikmeyle bilgi sızdırma (kör SQLi)"),
    ("Şema keşfi", r"\b(information_schema|sysobjects|sqlite_master|pg_catalog|rdb\$database)\b", 3,
     "Veritabanı yapısını öğrenme girişimi"),
    ("Her zaman doğru koşul", r"\b(or|and)\b\s*\(?\s*(['\"]?)(\w+)\2\s*(=|like)\s*(['\"]?)\3(?!\w)", 3,
     "1=1 türü koşulla filtreyi etkisizleştirme"),
    ("Tırnakla kaçış", r"['\"]\s*\)*\s*\b(or|and|union|order\s+by|having)\b", 2,
     "Metin alanından çıkıp sorguya koşul ekleme"),
    ("SQL yorumu", r"(--|#\s*$|/\*)", 2, "Sorgunun kalanını yorum satırına çevirme"),
    ("Kodlama fonksiyonu", r"\b(char|chr|concat|unhex|regexp_substring|extractvalue|updatexml)\s*\(", 2,
     "Filtre atlatmak için karakter üretme"),
    ("Koşullu ifade", r"\bcase\s+when\b", 2, "Kör SQLi'de sık kullanılan koşullu ifade"),
]


def scan(text: str):
    found = []
    for name, pattern, weight, desc in RULES:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            found.append({"name": name, "match": m.group(0), "weight": weight, "description": desc,
                          "start": m.start(), "end": m.end()})
    return found


def severity(is_attack: bool, proba: float, findings) -> str:
    top = max((f["weight"] for f in findings), default=0)
    if not is_attack:
        return "düşük" if top >= 2 else "yok"
    if top >= 4:
        return "kritik"
    if top >= 3 or (proba >= 0.95 and len(findings) >= 2):
        return "yüksek"
    return "orta"
