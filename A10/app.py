import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

import requests
from flask import Flask, jsonify, render_template_string, request, url_for


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

CHEMBL_API_URL = "https://www.ebi.ac.uk/chembl/api/data/molecule.json"
MAX_SMILES_LENGTH = 1000
IMAGE_SIZE = (900, 700)


class RenderingDependencyError(RuntimeError):
    pass


PAGE_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>ChEMBL Compound Search</title>
    <style>
        body {
            max-width: 800px;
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
            min-width: 0;
            padding: 10px;
            font-family: monospace;
        }
        button {
            padding: 10px 16px;
            cursor: pointer;
        }
        button:disabled {
            cursor: wait;
        }
        .error {
            color: #a40000;
        }
        table {
            border-collapse: collapse;
            width: 100%;
            margin-bottom: 20px;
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
        #molecule-image {
            display: block;
            max-width: 100%;
            height: auto;
            border: 1px solid #ddd;
        }
    </style>
</head>
<body>
    <h1>ChEMBL Compound Search</h1>
    <form id="search-form">
        <label for="smiles" hidden>SMILES</label>
        <input id="smiles" name="smiles" type="text"
               placeholder="Enter a SMILES structure" maxlength="1000" required>
        <button id="submit-button" type="submit">Search</button>
    </form>
    <p id="status" role="status" aria-live="polite"></p>
    <section id="result" aria-live="polite"></section>

    <script>
        const form = document.getElementById("search-form");
        const input = document.getElementById("smiles");
        const button = document.getElementById("submit-button");
        const status = document.getElementById("status");
        const result = document.getElementById("result");

        function addRow(table, label, value) {
            const row = document.createElement("tr");
            const heading = document.createElement("th");
            const cell = document.createElement("td");
            heading.textContent = label;
            cell.textContent = value === null || value === undefined || value === ""
                ? "-" : String(value);
            row.append(heading, cell);
            table.appendChild(row);
        }

        form.addEventListener("submit", async (event) => {
            event.preventDefault();
            result.replaceChildren();
            status.className = "";
            status.textContent = "Searching ChEMBL and generating the 3D image…";
            button.disabled = true;

            try {
                const response = await fetch("/api/search", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({smiles: input.value})
                });
                const data = await response.json();
                if (!response.ok) {
                    throw new Error(data.error || "The search failed.");
                }

                const title = document.createElement("h2");
                title.textContent = data.compound.name;
                const table = document.createElement("table");
                [
                    ["ChEMBL ID", "chembl_id"],
                    ["Canonical SMILES", "smiles"],
                    ["Molecular formula", "formula"],
                    ["Molecular weight", "molecular_weight"],
                    ["AlogP", "alogp"],
                    ["H-bond acceptors", "hba"],
                    ["H-bond donors", "hbd"],
                    ["Rotatable bonds", "rotatable_bonds"],
                    ["Polar surface area", "psa"],
                    ["Maximum development phase", "max_phase"]
                ].forEach(([label, key]) => addRow(table, label, data.compound[key]));

                const imageTitle = document.createElement("h2");
                imageTitle.textContent = "3D molecule image";
                const image = document.createElement("img");
                image.id = "molecule-image";
                image.src = data.image_url;
                image.alt = "POV-Ray 3D rendering of " + data.compound.name;
                result.append(title, table, imageTitle, image);
                status.textContent = "";
            } catch (error) {
                status.className = "error";
                status.textContent = error.message;
            } finally {
                button.disabled = false;
            }
        });
    </script>
</body>
</html>
"""


def search_compound(smiles):
    searches = (
        {"molecule_structures__canonical_smiles__exact": smiles},
        {"molecule_structures__canonical_smiles__flexmatch": smiles},
    )

    for search_params in searches:
        response = requests.get(
            CHEMBL_API_URL,
            params={**search_params, "limit": 1},
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("ChEMBL returned an unexpected response.")
        molecules = payload.get("molecules", [])
        if molecules:
            molecule = molecules[0]
            properties = molecule.get("molecule_properties") or {}
            structures = molecule.get("molecule_structures") or {}
            return {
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

    return None


def run_command(command, tool_name, working_directory):
    try:
        result = subprocess.run(
            command,
            cwd=working_directory,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{tool_name} timed out.") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not run {tool_name}: {exc}") from exc

    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        if detail:
            detail = detail[-1000:]
            raise RuntimeError(f"{tool_name} failed: {detail}")
        raise RuntimeError(f"{tool_name} failed with exit code {result.returncode}.")


def create_molecule_image(smiles):
    obabel = shutil.which("obabel")
    povray = shutil.which("povray")
    if not obabel or not povray:
        missing = []
        if not obabel:
            missing.append("obabel")
        if not povray:
            missing.append("povray")
        raise RenderingDependencyError(
            "Required command-line tool(s) not found: "
            + ", ".join(missing)
            + ". Install them and ensure they are on PATH."
        )

    static_directory = Path(app.static_folder)
    static_directory.mkdir(parents=True, exist_ok=True)
    image_name = f"molecule_{uuid.uuid4().hex}.png"
    image_path = static_directory / image_name

    try:
        with tempfile.TemporaryDirectory(prefix="chem-search-") as workdir:
            pov_path = Path(workdir) / "molecule.pov"
            run_command(
                [obabel, f"-:{smiles}", "-O", str(pov_path), "--gen3D"],
                "Open Babel",
                workdir,
            )
            if not pov_path.is_file() or pov_path.stat().st_size == 0:
                raise RuntimeError("Open Babel did not create a POV-Ray scene.")

            width, height = IMAGE_SIZE
            run_command(
                [
                    povray,
                    f"+I{pov_path}",
                    f"+O{image_path}",
                    "+FN",
                    f"+W{width}",
                    f"+H{height}",
                    "-D",
                ],
                "POV-Ray",
                workdir,
            )
            if not image_path.is_file() or image_path.stat().st_size == 0:
                raise RuntimeError("POV-Ray did not create an image.")
    except (OSError, RuntimeError):
        image_path.unlink(missing_ok=True)
        raise

    return image_name


@app.get("/")
def index():
    return render_template_string(PAGE_TEMPLATE)


@app.post("/api/search")
def api_search():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("smiles"), str):
        return jsonify(error="Send a JSON object with a SMILES string."), 400

    smiles = data["smiles"].strip()
    if not smiles:
        return jsonify(error="Please enter a SMILES structure."), 400
    if len(smiles) > MAX_SMILES_LENGTH:
        return jsonify(error="The SMILES structure is too long."), 400
    if any(ord(character) < 32 for character in smiles):
        return jsonify(error="The SMILES structure contains invalid characters."), 400

    try:
        compound = search_compound(smiles)
    except (requests.RequestException, ValueError) as exc:
        return jsonify(error=f"Could not retrieve compound data from ChEMBL: {exc}"), 502

    if compound is None:
        return jsonify(error="No compound matching this SMILES was found in ChEMBL."), 404

    try:
        image_name = create_molecule_image(smiles)
    except RenderingDependencyError as exc:
        return jsonify(error=str(exc)), 503
    except RuntimeError as exc:
        return jsonify(error=f"Could not generate the molecule image: {exc}"), 500

    return jsonify(
        compound=compound,
        image_url=url_for("static", filename=image_name),
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
