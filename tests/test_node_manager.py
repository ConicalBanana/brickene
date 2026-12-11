"""Browser tests for the Node Manager and Node Wizard."""

import re

import pytest
from playwright.sync_api import Page, expect

EDITOR_PAGE = "http://127.0.0.1:8081/index.html"
WIZARD_PAGE = "http://127.0.0.1:8081/node_wizard.html"
BRICKS_API = "http://127.0.0.1:8765/bricks"
MARVIN_TEST_DOUBLE = """(() => {
  let smiles = '';
  let onChange;
  window.changeTestStructure = (next) => { smiles = next; onChange(); };
  window.marvinDefaultSettings = new Proxy({}, { get: () => () => ({}) });
  window.marvin = { createMarvin: async () => ({
    on: (_event, handler) => { onChange = handler; },
    importDocument: async (value, { clearCanvas } = {}) => {
      smiles = clearCanvas === false && smiles ? `${smiles}.${value}` : value;
    },
    exportDocument: async () => ({ content: smiles }),
    isEmpty: () => !smiles,
  }) };
})();"""


@pytest.fixture(autouse=True)
def mock_marvin(page: Page) -> None:
    """Serve a test double for the external Marvin editor."""
    page.context.route(
        "http://127.0.0.1:8080/**",
        lambda route: route.fulfill(
            content_type="application/javascript",
            body=MARVIN_TEST_DOUBLE if route.request.url.endswith("/marvin.js") else "",
        ),
    )


def test_add_port_fills_the_lowest_number_gap(page: Page) -> None:
    """Adding a port reuses the first missing positive number."""

    page.goto(WIZARD_PAGE, wait_until="networkidle")
    page.wait_for_function("() => typeof window.changeTestStructure === 'function'")
    page.evaluate("() => window.changeTestStructure('[*:1]C([*:2])([*:4])[*:5]')")
    add_port = page.locator("#wizard-add-port")
    status = page.locator("#wizard-status")

    add_port.click()
    expect(status).to_contain_text("Added detached port [*:3].")
    add_port.click()
    expect(status).to_contain_text("Added detached port [*:6].")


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
        wizard.evaluate("() => window.changeTestStructure('[*:1]C')")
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
