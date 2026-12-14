import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import expect


APP_DIRECTORY = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:5000"


@pytest.fixture(scope="session")
def live_server():
    process = subprocess.Popen(
        [sys.executable, "app.py"],
        cwd=APP_DIRECTORY,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    for _ in range(40):
        if process.poll() is not None:
            output = process.stdout.read() if process.stdout else ""
            pytest.fail(f"Flask server exited during startup:\n{output}")
        try:
            with urllib.request.urlopen(BASE_URL, timeout=1):
                break
        except (OSError, urllib.error.URLError):
            time.sleep(0.25)
    else:
        process.terminate()
        pytest.fail("Flask server did not start within 10 seconds.")

    yield BASE_URL

    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def test_phenolsulfonic_acid_search(page, live_server):
    page.set_default_timeout(60_000)
    page.goto(live_server)

    smiles = "O=S(=O)(O)c1ccc(O)cc1"
    smiles_input = page.locator("#smiles")
    expect(smiles_input).to_be_visible()
    smiles_input.fill(smiles)
    expect(smiles_input).to_have_value(smiles)

    with page.expect_response(
        lambda response: response.url.endswith("/api/search")
        and response.request.method == "POST"
    ) as response_info:
        page.locator("#submit-button").click()

    response = response_info.value
    assert response.status == 200, response.text()

    payload = response.json()
    compound = payload["compound"]
    assert compound["name"]
    assert compound["chembl_id"]
    assert compound["chembl_id"].startswith("CHEMBL")
    assert compound["smiles"]
    assert payload["image_url"].startswith("/static/molecule_")

    expect(page.locator("#result h2").first).to_contain_text(compound["name"])
    expect(page.locator("#result table")).to_contain_text("ChEMBL ID")
    expect(page.locator("#result table")).to_contain_text(compound["chembl_id"])

    molecule_image = page.locator("#molecule-image")
    expect(molecule_image).to_be_visible()
    molecule_image.wait_for(state="visible")
    assert molecule_image.evaluate("(image) => image.complete && image.naturalWidth > 0")


def test_whitespace_smiles_shows_validation_error(page, live_server):
    page.set_default_timeout(60_000)
    page.goto(live_server)

    page.locator("#smiles").fill("   ")
    with page.expect_response(
        lambda response: response.url.endswith("/api/search")
        and response.request.method == "POST"
    ) as response_info:
        page.locator("#submit-button").click()

    response = response_info.value
    assert response.status == 400
    expect(page.locator("#status")).to_contain_text("Please enter")
