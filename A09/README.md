Search ChEMBL by SMILES and view the first match with a generated POV-Ray image.
The page updates without reloading.

On Linux or WSL, install Open Babel and POV-Ray:

```sh
sudo apt update
sudo apt install -y openbabel povray python3-venv
```

Clone the repository, create an environment, install dependencies, and run:

```sh
git clone git@github.com:prochazg/ci2.git
cd ci2/A09
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open http://127.0.0.1:5000, enter a SMILES structure, and select **Search**.
