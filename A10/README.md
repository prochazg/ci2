# A10

Aplikace hledá sloučeninu podle SMILES v databázi ChEMBL, zobrazí její údaje
a vytvoří 3D obrázek pomocí Open Babel a POV-Ray. Testy ověřují fungování
webového rozhraní pomocí Playwright a pytest.

```sh
git clone git@github.com:prochazg/ci2.git
cd ci2/A10
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
sudo apt update
sudo apt install -y openbabel povray
```

```sh
.venv/bin/python app.py
```

```sh
.venv/bin/python -m pytest -v
```
