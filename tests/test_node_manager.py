"""Browser tests for the Node Manager and Node Wizard."""

import json
import re

import pytest
from playwright.sync_api import Page, expect

EDITOR_PAGE = "http://127.0.0.1:8081/index.html"
WIZARD_PAGE = "http://127.0.0.1:8081/node_wizard.html"
BRICKS_API = "http://127.0.0.1:8765/bricks"
RESHIKI_TEST_WRAPPER = """
import { mount as mountEditor } from './editor.js?test=real';

export async function mount(element, options) {
  const editor = await mountEditor(element, options);
  window.testStructureEditor = editor;
  return editor;
}
"""


@pytest.fixture(autouse=True)
def expose_reshiki(page: Page) -> None:
    """Expose the real editor's SMILES API to the browser tests."""
    page.context.route(
        "**/node_modules/@ameyanagi/reshiki/src/editor.js",
        lambda route: route.fulfill(
            content_type="text/javascript", body=RESHIKI_TEST_WRAPPER
        ),
    )


def test_wizard_scrolls_to_definition_in_the_page(page: Page) -> None:
    """The document scroll reaches the definition below the editor."""
    page.goto(WIZARD_PAGE, wait_until="networkidle")
    expect(page.locator("#wizard-status")).to_contain_text("Draw a structure")

    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")

    expect(page.locator("#wizard-json-output")).to_be_in_viewport(ratio=1)


def test_wizard_panels_are_side_by_side_at_1920px(page: Page) -> None:
    """The editor and configuration fit in the same row on a wide screen."""
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(WIZARD_PAGE, wait_until="networkidle")
    expect(page.locator("#wizard-status")).to_contain_text("Draw a structure")

    editor = page.get_by_role("region", name="Chemical editor panel").bounding_box()
    config = page.get_by_role(
        "complementary", name="Node configuration panel"
    ).bounding_box()

    assert editor is not None and config is not None
    assert editor["y"] == pytest.approx(config["y"])
    assert editor["x"] + editor["width"] < config["x"]
    assert config["x"] + config["width"] <= 1920


def test_add_port_fills_the_lowest_number_gap(page: Page) -> None:
    """Add a carbon-bonded port fragment without disturbing existing structures."""

    page.goto(WIZARD_PAGE, wait_until="networkidle")
    add_port = page.locator("#wizard-add-port")
    status = page.locator("#wizard-status")

    expect(status).to_contain_text("Draw a structure")
    add_port.click()
    expect(status).to_contain_text("Added port fragment [*:1]C.")
    assert page.evaluate("() => window.testStructureEditor.save('smiles')") in {
        "[*:1]C",
        "C[*:1]",
    }
    page.evaluate(
        "() => window.testStructureEditor.load('[*:1]C([*:2])([*:4])[*:5]', 'smiles')"
    )
    original = json.loads(page.evaluate("() => window.testStructureEditor.save('rsk')"))

    add_port.click()
    expect(status).to_contain_text("Added port fragment [*:3]C.")
    add_port.click()
    expect(status).to_contain_text("Added port fragment [*:6]C.")
    updated = json.loads(page.evaluate("() => window.testStructureEditor.save('rsk')"))
    atoms = {atom["id"]: atom for atom in updated["atoms"]}
    assert all(atoms[atom["id"]] == atom for atom in original["atoms"])
    original_ids = {atom["id"] for atom in original["atoms"]}
    assert all(bond in updated["bonds"] for bond in original["bonds"])
    assert len(updated["atoms"]) == len(original_ids) + 4
    assert len(updated["bonds"]) == len(original["bonds"]) + 2
    for port_number in (3, 6):
        port = next(atom for atom in atoms.values() if atom["map_num"] == port_number)
        bond = [b for b in updated["bonds"] if port["id"] in (b["a"], b["b"])]
        assert len(bond) == 1 and bond[0]["order"] == 1
        (carbon_id,) = {bond[0]["a"], bond[0]["b"]} - {port["id"]}
        assert carbon_id not in original_ids
        assert atoms[carbon_id]["element"] == "C"
        assert not atoms[carbon_id]["no_implicit"]
    positions = {
        (atom["position"]["x"], atom["position"]["y"]) for atom in atoms.values()
    }
    assert len(positions) == len(atoms)
    port_numbers = sorted(
        atom["map_num"] for atom in atoms.values() if atom["element"] == "*"
    )
    assert port_numbers == list(range(1, 7))
    page.locator("#wizard-generate").click()
    expect(status).to_contain_text("Detected 6 port(s)")


def test_updating_node_from_manager_refreshes_open_canvases(page: Page) -> None:
    """Refresh catalog entries, image URLs, ports, and compatible connections."""

    preview = page.request.post(
        f"{BRICKS_API}/preview",
        data={
            "smiles": "[*:1]CC[*:2]",
            "name": "Catalog test node",
            "brick_type": "BRIDGE",
        },
    )
    assert preview.ok
    created = page.request.post(BRICKS_API, data=preview.json())
    assert created.ok
    brick_id = created.json()["definition"]["id"]

    try:
        page.goto(EDITOR_PAGE, wait_until="networkidle")
        page.evaluate(
            """brickId => {
              const editor = window.BrickeneFrontend;
              const source = editor.createNodeAt(410, 160, { brickId });
              for (const slotId of [0, 1]) {
                const target = editor.createNodeAt(810, 100 + slotId * 230, {
                  brickId: '39',
                });
                editor.createEdgeBetweenPorts(
                  { nodeId: source.id, slotId }, { nodeId: target.id, slotId: 0 },
                );
              }
              editor.selectOnlyNode(source.id);
            }""",
            brick_id,
        )
        node = page.locator('.node-component[data-node-id="1"]')
        expect(node.locator(".node-port")).to_have_count(2)
        expect(page.locator(".edge-group")).to_have_count(2)

        peer = page.context.new_page()
        peer.goto(EDITOR_PAGE, wait_until="networkidle")
        peer.evaluate(
            "brickId => window.BrickeneFrontend.createNodeAt(410, 160, { brickId })",
            brick_id,
        )

        page.locator(".menu-button[data-menu='node']").dispatch_event("click")
        with page.expect_popup() as manager_popup:
            page.get_by_role("menuitem", name="Node manager", exact=True).click()
        manager = manager_popup.value
        row = manager.locator(f'tr[data-brick-id="{brick_id}"]')
        with manager.expect_popup() as wizard_popup:
            row.get_by_role("button", name="Edit Catalog test node").click()
        wizard = wizard_popup.value
        expect(wizard.locator("#wizard-status")).to_contain_text("Editing node")
        wizard.locator("#wizard-node-name").fill("Refreshed catalog node")
        wizard.locator("#wizard-node-alias").fill("fresh-catalog-alias")
        wizard.evaluate("() => window.testStructureEditor.load('[*:1]C', 'smiles')")
        wizard.locator("#wizard-generate").click()
        expect(wizard.locator("#wizard-status")).to_contain_text("Detected 1 port")
        wizard.locator("#wizard-save").click()

        expect(wizard.locator("#wizard-status")).to_contain_text(
            "Updated node definition"
        )
        expect(row).to_contain_text("Refreshed catalog node")
        expect(node.locator(".node-name-label")).to_have_text("Refreshed catalog node")
        expect(node.locator(".node-image")).to_have_attribute(
            "src", re.compile(r"revision=")
        )
        expect(node.locator(".node-port")).to_have_count(1)
        expect(node).to_have_attribute("aria-selected", "true")
        expect(page.locator("#menu-state-copy")).to_contain_text(
            "ports no longer exist"
        )
        assert page.evaluate(
            "() => window.BrickeneFrontend.exportGraphState().edges"
        ) == [{"id": 1, "startNode": 1, "startPort": 0, "endNode": 2, "endPort": 0}]
        expect(peer.locator(".node-name-label")).to_have_text("Refreshed catalog node")

        page.locator("#canvas-viewport").click(position={"x": 640, "y": 540})
        page.keyboard.press("Shift+Q")
        page.locator("#port-command-input").fill("fresh-catalog-alias")
        expect(
            page.get_by_role("option", name=re.compile("Refreshed catalog node"))
        ).to_be_visible()
    finally:
        page.request.delete(f"{BRICKS_API}/{brick_id}")
