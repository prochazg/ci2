from flask import Flask, request
import requests


app = Flask(__name__)

CHEMBL_API_URL = "https://www.ebi.ac.uk/chembl/api/data/molecule.json"
MAX_SMILES_LENGTH = 1000

PAGE_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>ChEMBL Compound Search</title>
    <style>
        body {
            max-width: 760px;
            margin: 40px auto;
            padding: 0 20px;
            font-family: Arial, sans-serif;
            color: #222;
        }
        form {
            display: flex;
            gap: 10px;
            margin: 20px 0;
        }
        input[type="text"] {
            flex: 1;
            padding: 10px;
            font-family: monospace;
        }
        button {
            padding: 10px 16px;
            cursor: pointer;
        }
        .error {
            color: #a40000;
        }
        table {
            border-collapse: collapse;
            width: 100%;
        }
        th, td {
            border: 1px solid #ccc;
            padding: 8px;
            text-align: left;
        }
        th {
            width: 38%;
            background: #f3f3f3;
        }
    </style>
</head>
<body>
    <h1>ChEMBL Compound Search</h1>

    <form method="post">
        <label for="smiles" hidden>SMILES</label>
        <input
            id="smiles"
            name="smiles"
            type="text"
            value="{{ smiles }}"
            placeholder="Enter a SMILES structure"
            required
        >
        <button type="submit">Search</button>
    </form>

    {% if error %}
        <p class="error">{{ error }}</p>
    {% endif %}

    {% if compound %}
        <h2>{{ compound.name }}</h2>
        <table>
            <tr><th>ChEMBL ID</th><td>{{ compound.chembl_id or "-" }}</td></tr>
            <tr><th>Canonical SMILES</th><td>{{ compound.smiles or "-" }}</td></tr>
            <tr><th>Molecular formula</th><td>{{ compound.formula or "-" }}</td></tr>
            <tr><th>Molecular weight</th><td>{{ compound.molecular_weight or "-" }}</td></tr>
            <tr><th>AlogP</th><td>{{ compound.alogp or "-" }}</td></tr>
            <tr><th>H-bond acceptors</th><td>{{ compound.hba or "-" }}</td></tr>
            <tr><th>H-bond donors</th><td>{{ compound.hbd or "-" }}</td></tr>
            <tr><th>Rotatable bonds</th><td>{{ compound.rotatable_bonds or "-" }}</td></tr>
            <tr><th>Polar surface area</th><td>{{ compound.psa or "-" }}</td></tr>
            <tr><th>Maximum development phase</th><td>{{ compound.max_phase if compound.max_phase is not none else "-" }}</td></tr>
        </table>
    {% endif %}
</body>
</html>
"""


def search_compound(smiles):
    params = {
        "molecule_structures__canonical_smiles__exact": smiles,
        "limit": 1,
    }

    try:
        response = requests.get(CHEMBL_API_URL, params=params, timeout=20)
        response.raise_for_status()
        molecules = response.json().get("molecules", [])

        if not molecules:
            params = {
                "molecule_structures__canonical_smiles__flexmatch": smiles,
                "limit": 1,
            }
            response = requests.get(CHEMBL_API_URL, params=params, timeout=20)
            response.raise_for_status()
            molecules = response.json().get("molecules", [])

        if not molecules:
            return None, "No compound matching this SMILES was found in ChEMBL."

        molecule = molecules[0]
        properties = molecule.get("molecule_properties") or {}
        structures = molecule.get("molecule_structures") or {}

        compound = {
            "name": molecule.get("pref_name")
            or molecule.get("molecule_chembl_id")
            or "Unnamed compound",
            "chembl_id": molecule.get("molecule_chembl_id"),
            "smiles": structures.get("canonical_smiles"),
            "formula": properties.get("full_molformula"),
            "molecular_weight": properties.get("full_mwt"),
            "alogp": properties.get("alogp"),
            "hba": properties.get("hba"),
            "hbd": properties.get("hbd"),
            "rotatable_bonds": properties.get("rtb"),
            "psa": properties.get("psa"),
            "max_phase": molecule.get("max_phase"),
        }
        return compound, None
    except requests.RequestException as exc:
        return None, f"ChEMBL could not be reached: {exc}"
    except ValueError:
        return None, "ChEMBL returned invalid response data."


@app.route("/", methods=["GET", "POST"])
def index():
    smiles = ""
    compound = None
    error = None

    if request.method == "POST":
        smiles = request.form.get("smiles", "").strip()
        if not smiles:
            error = "Please enter a SMILES structure."
        elif len(smiles) > MAX_SMILES_LENGTH:
            error = "The SMILES structure is too long."
        else:
            compound, error = search_compound(smiles)

    from flask import render_template_string

    return render_template_string(
        PAGE_TEMPLATE,
        smiles=smiles,
        compound=compound,
        error=error,
    )


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False,
    )
