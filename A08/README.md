Search ChEMBL by SMILES using a Flask web page.

```
git clone git@github.com:prochazg/ci2.git
cd ci2\A08
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000 and submit a SMILES.

Example (student 9): **Phenolsulfonic acid**
SMILES: `O=S(=O)(O)c1ccc(O)cc1`
Result: paste the compound details returned by ChEMBL.

