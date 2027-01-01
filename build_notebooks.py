import nbformat as nbf
from nbclient import NotebookClient

def build(path, cells):
    nb = nbf.v4.new_notebook()
    nb.cells = [(nbf.v4.new_markdown_cell if k == "md" else nbf.v4.new_code_cell)(s.strip()) for k, s in cells]
    NotebookClient(nb, timeout=900, resources={"metadata": {"path": "notebooks"}}).execute()
    nbf.write(nb, path)

SETUP = """
import sys; sys.path.insert(0, '..')
import pandas as pd, numpy as np, matplotlib.pyplot as plt
from sqli.preprocess import load_dataset, clean_dataset, normalize, template
FIG = '../rapor/figurler/'
"""

build("notebooks/1_veri_analizi.ipynb", [
 ("md", "# SQL Injection Veri Analizi\nVeri: `Modified_SQL_Dataset.csv` (Kaggle kaynaklı, GitHub kopyası). Bu defterde model eğitilmez."),
 ("code", SETUP + "raw = load_dataset('../data/Modified_SQL_Dataset.csv'); print(raw.shape); raw.head()"),
 ("md", "## 1. Sınıf dağılımı\nVeri setinde beklenen 2 yerine **3 etiket** var."),
 ("code", "for l in [0,1,2]:\n    print(l, raw[raw.Label==l].Query.sample(5, random_state=1).tolist())"),
 ("code", """names = {0:'Normal SQL', 1:'SQL injection', 2:'Düz girdi'}
c = raw.Label.map(names).value_counts(); print(c)
ax = c.plot.bar(color=['#4c78a8','#e45756','#72b7b2'], rot=0); ax.set_ylabel('Örnek'); ax.bar_label(ax.containers[0])
plt.title('Sınıf dağılımı'); plt.tight_layout(); plt.savefig(FIG+'sinif.png', dpi=150); plt.show()
print('İkili problemde saldırı oranı:', round((raw.Label==1).mean(),3))"""),
 ("md", "## 2. Veri kalitesi"),
 ("code", """print('Boş değer:', int(raw.isna().sum().sum()))
print('Birebir tekrar:', int(raw.duplicated().sum()))
t = raw.Query.map(normalize)
print('Normalleştirme sonrası tekrar:', int(t.duplicated().sum()))
print('Çelişkili etiketli metin:', int((raw.groupby(t).Label.nunique()>1).sum()))
print('Farklı kalıp sayısı:', t.map(template).nunique(), '/', t.nunique())"""),
 ("md", "## 3. Örnek uzunlukları\nDüz girdiler çok kısa, saldırılar uzun: model uzunluğu kestirme yol olarak öğrenebilir."),
 ("code", """raw['uzunluk'] = raw.Query.str.len(); print(raw.groupby(raw.Label.map(names)).uzunluk.describe().round(1))
for l,col in zip([0,1,2],['#4c78a8','#e45756','#72b7b2']):
    plt.hist(raw[raw.Label==l].uzunluk.clip(upper=400), bins=60, alpha=.65, label=names[l], color=col)
plt.legend(); plt.xlabel('Karakter (400 ile sınırlandı)'); plt.title('Uzunluk dağılımı'); plt.tight_layout(); plt.savefig(FIG+'uzunluk.png', dpi=150); plt.show()"""),
 ("md", "## 4. Sık tekrarlayan kalıplar"),
 ("code", """pats = {"tek tırnak":"'", "yorum --":"--", "#":"#", "=":"=", "or":r"\\bor\\b", "and":r"\\band\\b",
        "union":r"\\bunion\\b", "select":r"\\bselect\\b", "sleep":r"\\bsleep\\b", "char(":r"char\\s*\\("}
q = raw.Query.str.lower()
tab = pd.DataFrame({names[l]: {k: q[raw.Label==l].str.contains(p).mean()*100 for k,p in pats.items()} for l in [0,1,2]})
print(tab.round(1))
tab.plot.barh(figsize=(8,5), color=['#4c78a8','#e45756','#72b7b2']); plt.xlabel('İçeren örnek (%)'); plt.title('Kalıp sıklığı'); plt.tight_layout(); plt.savefig(FIG+'kalip.png', dpi=150); plt.show()"""),
 ("code", """from sklearn.feature_extraction.text import CountVectorizer
for l in [0,1]:
    v = CountVectorizer(token_pattern=r"[a-z_]{2,}"); X = v.fit_transform(q[raw.Label==l]); n = np.asarray(X.sum(0)).ravel()
    print(names[l], [(v.get_feature_names_out()[i], int(n[i])) for i in n.argsort()[::-1][:15]])"""),
 ("md", """## 5. Şüpheli ve ilginç bulgular
- **Normal SQL örneklerinin yaklaşık %94'ü `select` içeriyor** ve rastgele İngilizce kelimelerle üretilmiş şablonlar gibi görünüyor. Gerçek uygulama trafiğini temsil etmeyebilir.
- **Etiket 2** ad, adres, e-posta, sayı gibi form girdileri. İkili problemde saldırı olmayan sınıfa katıyoruz.
- Saldırıların bir kısmı tek karakter veya anlamsız parçalar (etiket gürültüsü olabilir):"""),
 ("code", "print(raw[(raw.Label==1)&(raw.uzunluk<=3)].Query.tolist())"),
 ("md", "Bu bulgular yüksek test skorlarının gerçek dünyada aynen beklenmemesi gerektiğini gösterir. Model defterinde kalıp bazlı bölme ve elle yazılmış zor örneklerle bunu sınıyoruz."),
])

build("notebooks/2_model_gelistirme.ipynb", [
 ("md", "# Model Geliştirme\nKarakter n-gram TF-IDF + 4 algoritma. Aynı kalıbın eğitim ve teste birlikte düşmemesi için **grup bazlı** bölme kullanılır. En iyi model test setine bakılmadan, eğitim setindeki 5 katlı çapraz doğrulama ile seçilir."),
 ("code", SETUP + """import json, time, joblib
from sklearn.model_selection import StratifiedGroupKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import *
df = clean_dataset(load_dataset('../data/Modified_SQL_Dataset.csv'))
groups = df.text.map(template)
tr, te = next(StratifiedGroupKFold(5, shuffle=True, random_state=42).split(df.text, df.Label, groups))
Xtr, ytr, Xte, yte = df.text.iloc[tr], df.y.iloc[tr], df.text.iloc[te], df.y.iloc[te]
print('temiz veri', len(df), '| eğitim', len(tr), '| test', len(te), '| testte saldırı', int(yte.sum()))"""),
 ("code", """def pipe(clf):
    return Pipeline([('tfidf', TfidfVectorizer(analyzer='char', ngram_range=(1,4), min_df=3, max_features=60000, sublinear_tf=True, lowercase=False)), ('clf', clf)])
models = {
  'Naive Bayes': pipe(MultinomialNB(alpha=0.1)),
  'Lojistik Regresyon': pipe(LogisticRegression(C=10, max_iter=3000, class_weight='balanced')),
  'Doğrusal SVM': pipe(CalibratedClassifierCV(LinearSVC(C=1, class_weight='balanced'), cv=3)),
  'Rastgele Orman': pipe(RandomForestClassifier(n_estimators=150, n_jobs=-1, random_state=42, class_weight='balanced')),
}
cv = StratifiedGroupKFold(5, shuffle=True, random_state=1)
results = []
for name, m in models.items():
    f1cv = cross_val_score(m, Xtr, ytr, groups=groups.iloc[tr], cv=cv, scoring='f1')
    t = time.time(); m.fit(Xtr, ytr); fit = time.time()-t
    p = m.predict_proba(Xte)[:,1]; pred = (p>=0.5).astype(int)
    t = time.time()
    for s in Xte.iloc[:100]: m.predict_proba([s])
    ms = (time.time()-t)*10
    tn, fp, fn, tp = confusion_matrix(yte, pred).ravel()
    results.append(dict(name=name, cv_f1=f1cv.mean(), cv_std=f1cv.std(), accuracy=accuracy_score(yte,pred), precision=precision_score(yte,pred),
        recall=recall_score(yte,pred), f1=f1_score(yte,pred), roc_auc=roc_auc_score(yte,p), pr_auc=average_precision_score(yte,p),
        fp=int(fp), fn=int(fn), tp=int(tp), tn=int(tn), train_s=fit, ms=ms))
res = pd.DataFrame(results).set_index('name'); res.round(4)"""),
 ("code", """ax = res[['precision','recall','f1']].plot.bar(rot=10, figsize=(9,4)); ax.set_ylim(res[['precision','recall','f1']].min().min()-.02, 1.001)
plt.legend(loc='lower right'); plt.title('Test metrikleri (eksen sıfırdan başlamıyor)'); plt.tight_layout(); plt.savefig(FIG+'metrik.png', dpi=150); plt.show()
fig, axes = plt.subplots(1,4, figsize=(12,3))
for ax,(n,m) in zip(axes, models.items()):
    ConfusionMatrixDisplay.from_predictions(yte, m.predict(Xte), ax=ax, colorbar=False, display_labels=['normal','SQLi']); ax.set_title(n, fontsize=10)
plt.tight_layout(); plt.savefig(FIG+'karisiklik.png', dpi=150); plt.show()"""),
 ("md", "## Zor örnekler (eğitimde kullanılmadı)\nElle yazılmış, veri setinin kalıplarına benzemeyen girdiler."),
 ("code", """hard = [("o'brien",0),("rock and roll",0),("please select a union representative",0),("1+1=2",0),("drop me a line -- thanks",0),
 ("c# developer",0),("merhaba, siparişim nerede?",0),("select name from users where id = 5",0),
 ("admin' --",1),("' or 1=1 --",1),("1; drop table users",1),("' union select username, password from users --",1),
 ("1' and sleep(5)#",1),("%27%20OR%20%271%27%3D%271",1),("' or 'a'='a",1),("1 uni/**/on sel/**/ect 1,2",1)]
H = pd.DataFrame(hard, columns=['girdi','gercek'])
for n,m in models.items():
    H[n] = (m.predict_proba(H.girdi.map(normalize))[:,1]>=0.5).astype(int)
print({n: f"{(H[n]==H.gercek).sum()}/{len(H)}" for n in models}); H"""),
 ("code", """best = res.cv_f1.idxmax()
reason = (f"{best}, eğitim setindeki 5 katlı grup çapraz doğrulamada en yüksek ortalama F1 değerini aldı "
          f"({res.cv_f1[best]:.4f}). Test setinde {res.fn[best]} saldırıyı kaçırdı, {res.fp[best]} normal girdiyi yanlış işaretledi; tek sorgu süresi {res.ms[best]:.1f} ms.")
print(reason)
joblib.dump(models[best], '../models/best_model.joblib', compress=3)
joblib.dump(models['Naive Bayes'], '../models/quick_model.joblib', compress=3)
json.dump({'best': best, 'reason': reason, 'train_size': len(tr), 'test_size': len(te), 'models': results,
           'hard_examples': {n: int((H[n]==H.gercek).sum()) for n in models}, 'hard_total': len(H),
           'hard_errors': H[H[best]!=H.gercek].girdi.tolist()},
          open('../models/metrics.json','w', encoding='utf-8'), ensure_ascii=False, indent=2)"""),
])
