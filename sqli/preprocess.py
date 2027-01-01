"""Eğitimde ve serviste AYNI ön işleme kullanılır."""
import re
from urllib.parse import unquote_plus

import pandas as pd


def normalize(text: str) -> str:
    text = str(text)
    if re.search(r"%[0-9a-fA-F]{2}", text):      # URL kodlamasını çöz (%27 -> ')
        text = unquote_plus(text)
    return re.sub(r"\s+", " ", text).strip().lower()


def load_dataset(path):
    """Ham veri: 0 = normal SQL, 1 = SQL injection, 2 = düz kullanıcı girdisi."""
    df = pd.read_csv(path, encoding="latin-1")
    df.columns = [c.strip() for c in df.columns]
    return df


def clean_dataset(df):
    df = df.copy()
    df["text"] = df.Query.map(normalize)
    df = df[df.text != ""]
    # aynı metne çelişkili etiket verilmişse hepsini çıkar, sonra tekrarları at
    df = df[df.groupby("text").Label.transform("nunique") == 1]
    df = df.drop_duplicates("text").reset_index(drop=True)
    df["y"] = (df.Label == 1).astype(int)
    return df


def template(text: str) -> str:
    """Sayıları ve tırnak içlerini maskele: aynı kalıp hem eğitime hem teste düşmesin."""
    return re.sub(r"\d+", "0", re.sub(r"'[^']*'", "'x'", text))
