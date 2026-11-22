from pathlib import Path
import json
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
path=ROOT/"data"/"raw"/"dataset.tsv"
if not path.exists(): raise SystemExit(f"Missing dataset: {path}")
df=pd.read_csv(path,sep="\t")
report={"file":str(path.relative_to(ROOT)),"rows":int(len(df)),"columns":list(df.columns),"missing_by_column":{k:int(v) for k,v in df.isna().sum().items()},"exact_duplicate_rows":int(df.duplicated().sum()),"duplicate_text_rows":int(df["text"].duplicated().sum()) if "text" in df else None,"label_distribution":{str(k):int(v) for k,v in df["label"].value_counts(dropna=False).items()} if "label" in df else {},"category_distribution":{str(k):int(v) for k,v in df["Pattern Category"].value_counts(dropna=False).items()} if "Pattern Category" in df else {}}
(ROOT/"reports").mkdir(exist_ok=True)
(ROOT/"reports"/"dataset_audit.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print(json.dumps(report,indent=2))
