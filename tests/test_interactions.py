"""Playwright interaction tests – click position and action result accuracy.

Verifies that every geometrical calculation uses the container coordinate
system correctly, so clicks land where the user intends at any scale.

Run after starting the servers with ./start.sh:

    conda activate brick
    pytest tests/test_interactions.py -v

The tests connect to the http-server instance on port 8081 and the Python
render server on port 8765 (started by start.sh).
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Error, Frame, Page, expect

FRONTEND_BASE = "http://127.0.0.1:8081"
SMALL_PAGE = f"{FRONTEND_BASE}/iframe-example-small.html"
EDITOR_PAGE = f"{FRONTEND_BASE}/index.html"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def get_editor_frame(page: Page, timeout: int = 10_000) -> Frame:
    """Return the Frame object for the embedded Brickene editor iframe."""
    page.wait_for_load_state("networkidle", timeout=timeout)
    frame = next((f for f in page.frames if "index.html" in f.url), None)
    assert frame is not None, "Brickene editor iframe not found in page frames"
    return frame


# ---------------------------------------------------------------------------
# Tests — getContainerScale()
# ---------------------------------------------------------------------------


class TestContainerScale:
    """getContainerScale() must reflect the #editor-root transform ratio."""

    def test_scale_is_half_when_embedded(self, page: Page):
        """Editor embedded at scale=0.5 should report containerScale ≈ 0.5."""
        page.goto(SMALL_PAGE, wait_until="networkidle")
        frame = get_editor_frame(page)
        cs = frame.evaluate("() => window.BrickeneFrontend.getContainerScale()")
        assert abs(cs - 0.5) < 0.05, f"Expected containerScale ≈ 0.5, got {cs}"

    def test_scale_is_one_when_loaded_directly(self, page: Page):
        """Editor loaded without ?scale should report containerScale = 1."""
        page.goto(EDITOR_PAGE, wait_until="networkidle")
        cs = page.evaluate("() => window.BrickeneFrontend.getContainerScale()")
        assert abs(cs - 1.0) < 0.05, f"Expected containerScale ≈ 1.0, got {cs}"

    def test_scale_is_half_when_url_param_set(self, page: Page):
        """Editor loaded with ?scale=0.5 should report containerScale ≈ 0.5."""
        page.goto(f"{EDITOR_PAGE}?scale=0.5", wait_until="networkidle")
        cs = page.evaluate("() => window.BrickeneFrontend.getContainerScale()")
        assert abs(cs - 0.5) < 0.05, f"Expected containerScale ≈ 0.5, got {cs}"


# ---------------------------------------------------------------------------
# Tests — context menu position
# ---------------------------------------------------------------------------


class TestContextMenuPosition:
    """Context menu must appear at the visual click position for any scale."""

    def test_right_click_opens_context_menu(self, page: Page):
        """Right-clicking the canvas inside the iframe must open the menu."""
        page.goto(SMALL_PAGE, wait_until="networkidle")
        frame = get_editor_frame(page)

        canvas = frame.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)

        canvas.click(button="right")
        menu = frame.locator("#canvas-context-menu")
        expect(menu).to_have_class(re.compile(r"is-open"), timeout=3000)

    def test_context_menu_position_within_canvas_bounds(self, page: Page):
        """Menu CSS left/top must be inside the canvas viewport bounds."""
        page.goto(SMALL_PAGE, wait_until="networkidle")
        frame = get_editor_frame(page)

        canvas = frame.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)

        canvas.click(button="right")
        expect(frame.locator("#canvas-context-menu")).to_have_class(
            re.compile(r"is-open"), timeout=3000
        )

        style_left = frame.evaluate(
            "() => parseFloat("
            "document.getElementById('canvas-context-menu').style.left)"
        )
        style_top = frame.evaluate(
            "() => parseFloat("
            "document.getElementById('canvas-context-menu').style.top)"
        )
        canvas_w = frame.evaluate(
            "() => document.getElementById('canvas-viewport').offsetWidth"
        )
        canvas_h = frame.evaluate(
            "() => document.getElementById('canvas-viewport').offsetHeight"
        )

        assert 0 <= style_left <= canvas_w, (
            f"Menu left {style_left}px outside canvas width {canvas_w}px"
        )
        assert 0 <= style_top <= canvas_h, (
            f"Menu top {style_top}px outside canvas height {canvas_h}px"
        )

    def test_context_menu_position_near_click_at_scale_half(self, page: Page):
        """At scale=0.5 menu left/top should be near the logical click position.

        The menu's CSS left value lives in the canvas viewport's logical
        coordinate space.  At containerScale=0.5, a visual click at position
        (visual_cx, visual_cy) inside the canvas maps to logical position
        ≈ visual_cx / cs inside the canvas's own coordinate space.
        """
        page.goto(SMALL_PAGE, wait_until="networkidle")
        frame = get_editor_frame(page)

        canvas = frame.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)

        # Click at the centre of the canvas (position relative to element).
        canvas_box = canvas.bounding_box()
        assert canvas_box is not None
        visual_cx = canvas_box["width"] / 2
        visual_cy = canvas_box["height"] / 2

        canvas.click(button="right", position={"x": visual_cx, "y": visual_cy})
        expect(frame.locator("#canvas-context-menu")).to_have_class(
            re.compile(r"is-open"), timeout=3000
        )

        cs = frame.evaluate("() => window.BrickeneFrontend.getContainerScale()")
        style_left = frame.evaluate(
            "() => parseFloat("
            "document.getElementById('canvas-context-menu').style.left)"
        )
        canvas_logical_w = frame.evaluate(
            "() => document.getElementById('canvas-viewport').offsetWidth"
        )

        # Expected: the menu appears near the logical centre of the canvas.
        expected_logical_x = canvas_logical_w / 2
        # Allow ±20 % of canvas logical width as tolerance.
        tolerance = canvas_logical_w * 0.20
        assert abs(style_left - expected_logical_x) < tolerance, (
            f"Menu left {style_left:.0f}px not near canvas logical centre "
            f"{expected_logical_x:.0f}px (cs={cs:.2f}, tol={tolerance:.0f}px)"
        )


# ---------------------------------------------------------------------------
# Tests — canvas pan accuracy
# ---------------------------------------------------------------------------


class TestCanvasPan:
    """Canvas offset change must equal drag distance / containerScale."""

    def test_pan_offset_accounts_for_scale(self, page: Page):
        """At scale=0.5 a 100 visual-px drag must move the canvas 200 logical px.

        This test loads the editor directly (not inside an iframe) so that
        mouse drag coordinates map 1-to-1 with the page viewport pixels.
        """
        page.goto(f"{EDITOR_PAGE}?scale=0.5", wait_until="networkidle")

        canvas = page.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)

        cs = page.evaluate("() => window.BrickeneFrontend.getContainerScale()")
        assert abs(cs - 0.5) < 0.05, f"Expected cs ≈ 0.5, got {cs}"

        initial_offset = page.evaluate(
            "() => { const ui = window.BrickeneFrontend.getUiState();"
            " return { x: ui.canvasOffset.x, y: ui.canvasOffset.y }; }"
        )

        canvas_box = canvas.bounding_box()
        assert canvas_box is not None
        cx = canvas_box["x"] + canvas_box["width"] / 2
        cy = canvas_box["y"] + canvas_box["height"] / 2

        drag_px = 100  # visual pixels to drag

        # Activate pan mode with Space, drag, release.
        page.keyboard.down("Space")
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(cx + drag_px, cy)
        page.keyboard.up("Space")
        page.mouse.up()
        assert page.evaluate(
            "() => window.BrickeneFrontend.getUiState().canvasPanState === null"
        )

        final_offset = page.evaluate(
            "() => { const ui = window.BrickeneFrontend.getUiState();"
            " return { x: ui.canvasOffset.x, y: ui.canvasOffset.y }; }"
        )

        expected_dx = drag_px / cs  # 100 / 0.5 = 200 logical px
        actual_dx = final_offset["x"] - initial_offset["x"]

        assert abs(actual_dx - expected_dx) < 15, (
            f"Canvas x-offset changed by {actual_dx:.1f}px, "
            f"expected {expected_dx:.1f}px "
            f"(drag={drag_px}px, cs={cs:.2f})"
        )

    def test_pan_offset_at_scale_one(self, page: Page):
        """At scale=1 (no transform) a 100 visual-px drag must move 100 logical px."""
        page.goto(EDITOR_PAGE, wait_until="networkidle")

        canvas = page.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)

        initial_offset = page.evaluate(
            "() => { const ui = window.BrickeneFrontend.getUiState();"
            " return { x: ui.canvasOffset.x, y: ui.canvasOffset.y }; }"
        )

        canvas_box = canvas.bounding_box()
        assert canvas_box is not None
        cx = canvas_box["x"] + canvas_box["width"] / 2
        cy = canvas_box["y"] + canvas_box["height"] / 2

        drag_px = 100

        page.keyboard.down("Space")
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(cx + drag_px, cy)
        page.mouse.up()
        page.keyboard.up("Space")

        final_offset = page.evaluate(
            "() => { const ui = window.BrickeneFrontend.getUiState();"
            " return { x: ui.canvasOffset.x, y: ui.canvasOffset.y }; }"
        )

        actual_dx = final_offset["x"] - initial_offset["x"]
        assert abs(actual_dx - drag_px) < 10, (
            f"At scale=1: canvas x-offset changed by {actual_dx:.1f}px, "
            f"expected {drag_px}px"
        )


# ---------------------------------------------------------------------------
# Tests — marquee selection
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("embedded", [False, True], ids=["direct", "iframe"])
def test_marquee_anchor_follows_canvas_during_auto_pan(page: Page, embedded: bool):
    """Auto-pan moves the marquee's starting corner with the canvas."""
    page.goto(SMALL_PAGE if embedded else EDITOR_PAGE, wait_until="networkidle")
    frame = get_editor_frame(page) if embedded else page.main_frame
    setup = frame.evaluate("""() => {
      const frontend = window.BrickeneFrontend;
      const { offsetWidth, offsetHeight } = frontend.dom.componentLayer;
      const ui = frontend.getUiState();
      ui.canvasOffset = { x: 40, y: 24 };
      ui.canvasScale = 1.25;
      frontend.applyViewportOffset();

      const node = frontend.createNodeAt(
        (offsetWidth * 0.62 - ui.canvasOffset.x) / ui.canvasScale,
        (offsetHeight * 0.55 - ui.canvasOffset.y) / ui.canvasScale,
        { brickId: '39' },
      );
      return { layerWidth: offsetWidth, offset: ui.canvasOffset, nodeId: node.id };
    }""")

    layer = frame.locator("#component-layer").bounding_box()
    assert layer is not None
    display_scale = layer["width"] / setup["layerWidth"]
    start_x = layer["x"] + layer["width"] * 0.55
    end_x = layer["x"] + layer["width"] - 2
    start_y = layer["y"] + layer["height"] * 0.45
    end_y = layer["y"] + layer["height"] - 2
    page.mouse.move(start_x, start_y)
    page.mouse.down()
    page.mouse.move(end_x, end_y, steps=12)

    offset = frame.evaluate(
        "() => window.BrickeneFrontend.getUiState().canvasOffset"
    )
    assert offset["x"] < setup["offset"]["x"]
    assert offset["y"] < setup["offset"]["y"]
    marquee = frame.locator("#selection-rect")
    box = marquee.bounding_box()
    assert box is not None
    assert box["x"] == pytest.approx(
        start_x + (offset["x"] - setup["offset"]["x"]) * display_scale, abs=2
    )
    assert box["y"] == pytest.approx(
        start_y + (offset["y"] - setup["offset"]["y"]) * display_scale, abs=2
    )
    assert box["x"] + box["width"] == pytest.approx(end_x, abs=2)
    assert box["y"] + box["height"] == pytest.approx(end_y, abs=2)

    page.mouse.up()
    expect(marquee).to_be_hidden()
    node = frame.locator(f'.node-component[data-node-id="{setup["nodeId"]}"]')
    expect(node).to_have_attribute("aria-selected", "true")


# ---------------------------------------------------------------------------
# Tests — world coordinate at right-click matches node creation target
# ---------------------------------------------------------------------------


class TestNodeCreationTarget:
    """canvasContextTarget must encode the world point under the right-click."""

    def test_context_target_set_on_right_click(self, page: Page):
        """Right-clicking canvas must record a valid world-coordinate target."""
        page.goto(SMALL_PAGE, wait_until="networkidle")
        frame = get_editor_frame(page)

        canvas = frame.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)

        canvas.click(button="right")
        expect(frame.locator("#canvas-context-menu")).to_have_class(
            re.compile(r"is-open"), timeout=3000
        )

        target = frame.evaluate(
            "() => { const ui = window.BrickeneFrontend.getUiState();"
            " return ui.canvasContextTarget; }"
        )
        assert target is not None, "canvasContextTarget was not set after right-click"
        assert "x" in target and "y" in target, (
            f"canvasContextTarget missing x/y: {target}"
        )

    def test_context_target_near_canvas_centre_at_scale_half(self, page: Page):
        """At scale=0.5 a right-click at canvas centre should land near world (0,0).

        The initial canvas state has offset=(0,0) and canvasScale=1, so the
        world coordinate under the visual centre of the canvas component layer
        is approximately (0, 0).  We verify that the target is within a
        reasonable range of the component-layer centre.
        """
        page.goto(SMALL_PAGE, wait_until="networkidle")
        frame = get_editor_frame(page)

        canvas = frame.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)

        canvas_box = canvas.bounding_box()
        assert canvas_box is not None

        canvas.click(
            button="right",
            position={"x": canvas_box["width"] / 2, "y": canvas_box["height"] / 2},
        )
        expect(frame.locator("#canvas-context-menu")).to_have_class(
            re.compile(r"is-open"), timeout=3000
        )

        target = frame.evaluate(
            "() => window.BrickeneFrontend.getUiState().canvasContextTarget"
        )
        # The component layer has a finite size; world coords should be
        # a real number (not NaN/Infinity) within a broad range.
        assert isinstance(target["x"], (int, float)), "target.x is not a number"
        assert isinstance(target["y"], (int, float)), "target.y is not a number"
        assert not (target["x"] != target["x"]), "target.x is NaN"  # NaN check
        # At initial state the canvas origin is visible; x and y should be
        # within the logical component-layer dimensions (≤ ±2000 px).
        assert abs(target["x"]) < 2000, f"target.x={target['x']:.1f} out of range"
        assert abs(target["y"]) < 2000, f"target.y={target['y']:.1f} out of range"


# ---------------------------------------------------------------------------
# Tests — edge dragging
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("embedded", [False, True], ids=["direct", "iframe"])
def test_drag_second_edge_from_node_with_an_existing_edge(page: Page, embedded: bool):
    """A node's remaining free port can start another edge."""
    page.goto(SMALL_PAGE if embedded else EDITOR_PAGE, wait_until="networkidle")
    frame = get_editor_frame(page) if embedded else page.main_frame
    frame.evaluate("""() => {
      const nodes = [
        { id: 1, nodeTypeId: '30', x: 390, y: 225, ports: 2 },
        { id: 2, nodeTypeId: '39', x: 805, y: 110, ports: 1 },
        { id: 3, nodeTypeId: '39', x: 805, y: 365, ports: 1 },
      ].map(({ ports, ...node }) => ({
        ...node,
        portConfiguration: Array.from({ length: ports }, (_, slotId) => ({
          slotId, actualPortId: String(slotId + 1),
        })),
      }));
      window.BrickeneFrontend.importGraphState({
        version: 1,
        nodes,
        edges: [{ id: 1, startNode: 1, startPort: 0, endNode: 2, endPort: 0 }],
      });
      window.BrickeneFrontend.selectOnlyEdge(1);
    }""")

    source = frame.locator('.node-port[data-node-id="1"][data-slot-id="1"]')
    target = frame.locator('.node-port[data-node-id="3"][data-slot-id="0"]')
    canvas = frame.locator("#canvas-viewport")

    source.hover(timeout=3000)
    page.mouse.down()
    expect(canvas).to_have_class(re.compile(r"\bis-edge-dragging\b"), timeout=1000)
    box = target.bounding_box()
    assert box is not None
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=8)
    page.mouse.up()

    edges = frame.evaluate("() => window.BrickeneFrontend.exportGraphState().edges")
    assert edges == [
        {"id": 1, "startNode": 1, "startPort": 0, "endNode": 2, "endPort": 0},
        {"id": 2, "startNode": 1, "startPort": 1, "endNode": 3, "endPort": 0},
    ]

    occupied = frame.locator('.node-port[data-node-id="1"][data-slot-id="0"]')
    occupied.click(timeout=3000)
    expect(frame.locator("#menu-state-copy")).to_contain_text("already occupied")
    expect(canvas).not_to_have_class(re.compile(r"\bis-interacting\b"))


def test_edge_drag_rejects_other_port_on_same_node(page: Page):
    """Dragging between two ports of one node must not create an edge."""
    page.goto(EDITOR_PAGE, wait_until="networkidle")
    page.evaluate("""() => {
      window.BrickeneFrontend.createNodeAt(430, 180, { brickId: '30' });
    }""")
    source = page.locator('.node-port[data-node-id="1"][data-slot-id="0"]')
    target = page.locator('.node-port[data-node-id="1"][data-slot-id="1"]')
    source.hover(timeout=3000)
    page.mouse.down()
    box = target.bounding_box()
    assert box is not None
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=8)
    expect(target).not_to_have_class(re.compile(r"\bis-hover-target\b"))
    page.mouse.up()

    expect(page.locator("#menu-state-copy")).to_have_text(
        "A node cannot connect to itself."
    )
    assert page.evaluate("() => window.BrickeneFrontend.exportGraphState().edges") == []


def test_self_connection_rejection_preserves_existing_graph(page: Page):
    """Retargeting, import, and paste must preserve the graph on rejection."""
    page.goto(EDITOR_PAGE, wait_until="networkidle")
    snapshot = page.evaluate("""() => {
      const frontend = window.BrickeneFrontend;
      const first = frontend.createNodeAt(430, 180, { brickId: '30' });
      const second = frontend.createNodeAt(810, 200, { brickId: '39' });
      frontend.createEdgeBetweenPorts(
        { nodeId: first.id, slotId: 0 }, { nodeId: second.id, slotId: 0 },
      );
      return frontend.exportGraphState();
    }""")
    [edge] = snapshot["edges"]
    result = page.evaluate(
        """edge => window.BrickeneFrontend.retargetEdgeDestination(
          edge.id, { nodeId: edge.startNode, slotId: 1 },
        )""",
        edge,
    )
    assert result == {"success": False, "message": "A node cannot connect to itself."}

    invalid = {
        **snapshot,
        "edges": [{**edge, "endNode": edge["startNode"], "endPort": 1}],
    }
    for method in ("importGraphState", "pasteSelectionSnapshot"):
        with pytest.raises(Error, match=r"A node cannot connect to itself\."):
            page.evaluate(
                "([method, graph]) => window.BrickeneFrontend[method](graph)",
                [method, invalid],
            )
    assert page.evaluate("""() => {
      const frontend = window.BrickeneFrontend;
      const { nextNodeId, nextEdgeId } = frontend.getGraphState();
      return [frontend.exportGraphState(), nextNodeId, nextEdgeId];
    }""") == [snapshot, 3, 2]


# ---------------------------------------------------------------------------
# Tests — keyboard shortcuts work after clicking the iframe canvas
# ---------------------------------------------------------------------------


class TestKeyboardShortcuts:
    """Keyboard shortcuts must work after clicking inside the canvas area.

    Before the fix, event.preventDefault() on pointerdown suppressed the
    browser's default focus-transfer behaviour, so the iframe document lost
    keyboard focus and document.addEventListener("keydown") never fired.

    The fix adds tabindex="-1" to #canvas-viewport and explicitly calls
    canvasViewport.focus() at the top of the pointerdown listener.
    """

    def test_canvas_viewport_has_focus_after_click_direct(self, page: Page):
        """canvas-viewport must become document.activeElement after a click.

        The tabindex="-1" + explicit .focus() call ensures the element is
        focusable and receives focus on every pointerdown.
        """
        page.goto(EDITOR_PAGE, wait_until="networkidle")

        canvas = page.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)
        canvas.click()

        has_focus = page.evaluate(
            "() => document.activeElement"
            " === document.getElementById('canvas-viewport')"
        )
        assert has_focus, "canvas-viewport must have focus after clicking the canvas"

    def test_keyboard_shortcut_fires_after_canvas_click_direct(self, page: Page):
        """Cmd/Ctrl+Z (undo) produces a canvas message after clicking the canvas.

        Ctrl+Z always emits either "Undo applied." or "Nothing to undo.",
        so it is a reliable signal that the keydown handler ran.
        Uses Meta (Cmd) on macOS to match the editor's platform detection.
        """
        page.goto(EDITOR_PAGE, wait_until="networkidle")

        canvas = page.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)
        canvas.click()

        is_mac = page.evaluate(
            "() => /Mac/i.test(navigator.platform || navigator.userAgent)"
        )
        modifier = "Meta" if is_mac else "Control"
        page.keyboard.press(f"{modifier}+z")

        msg = page.locator("#menu-state-copy")
        expect(msg).to_have_text(
            re.compile(r"(undo applied|nothing to undo)", re.IGNORECASE),
            timeout=3000,
        )

    def test_shift_digit_creates_node_by_physical_key(self, page: Page):
        page.goto(EDITOR_PAGE, wait_until="networkidle")
        assert page.evaluate("() => window.BrickeneFrontend.keybindingsReady")
        page.locator("#canvas-viewport").click()
        before = page.evaluate(
            "() => window.BrickeneFrontend.getGraphState().nodes.length"
        )

        page.keyboard.press("Shift+Digit1")

        graph = page.evaluate("() => window.BrickeneFrontend.exportGraphState()")
        assert len(graph["nodes"]) == before + 1
        assert graph["nodes"][-1]["nodeTypeId"] == "43"

    def test_iframe_routes_arrows_by_focus(self, page: Page):
        page.goto(SMALL_PAGE, wait_until="networkidle")
        frame = get_editor_frame(page)
        assert frame.evaluate("() => window.BrickeneFrontend.keybindingsReady")
        page.evaluate("""() => {
          window.forwardedKeys = [];
          window.addEventListener('message', (event) => {
            if (event.data?.type === 'brickene:keydown') {
              window.forwardedKeys.push(event.data.key);
            }
          });
        }""")

        canvas = frame.locator("#canvas-viewport")
        canvas.click()
        page.keyboard.press("ArrowRight")
        page.wait_for_function("() => window.forwardedKeys.length === 1")

        page.keyboard.press("Shift+Q")
        query = frame.locator("#port-command-input")
        query.fill("abc")
        query.click()
        expect(query).to_be_focused()
        query.evaluate("input => input.setSelectionRange(0, 0)")
        page.keyboard.press("ArrowRight")
        assert query.evaluate("input => input.selectionStart") == 1
        page.keyboard.press("Escape")
        expect(canvas).to_be_focused()
        page.keyboard.press("ArrowLeft")
        page.wait_for_function("() => window.forwardedKeys.includes('ArrowLeft')")
        assert page.evaluate("() => window.forwardedKeys") == [
            "ArrowRight",
            "ArrowLeft",
        ]

    def test_user_chord_and_disabled_binding_survive_reload(self, page: Page):
        page.goto(EDITOR_PAGE, wait_until="networkidle")
        assert page.evaluate("() => window.BrickeneFrontend.keybindingsReady")
        page.evaluate("""() => window.BrickeneFrontend.keybindings.setUser([
          {key: 'Mod+z', command: '-graph.undo'},
          {key: 'Mod+k Mod+u', command: 'canvas.openNodeCommand',
           when: 'canvasFocus && !inputFocus'},
        ])""")
        page.reload(wait_until="networkidle")
        assert page.evaluate("() => window.BrickeneFrontend.keybindingsReady")
        assert not page.evaluate("""() => {
          const bindings = window.BrickeneFrontend.keybindings.list();
          return bindings.some(binding => binding.command === 'graph.undo');
        }""")
        page.evaluate("""() => {
          window.BrickeneFrontend.keybindings.register({
            key: 'Mod+k Mod+u', command: 'graph.undo', when: 'canvasFocus',
          });
        }""")

        page.locator("#canvas-viewport").click()
        modifier = page.evaluate("() => window.BrickeneFrontend.platform.isMacOS")
        primary = "Meta" if modifier else "Control"
        panel = page.locator("#port-command-input")
        page.keyboard.press(f"{primary}+k")
        page.keyboard.press("Escape")
        page.keyboard.press(f"{primary}+u")
        expect(panel).to_be_hidden()

        page.keyboard.press(f"{primary}+k")
        page.keyboard.press(f"{primary}+u")
        expect(panel).to_be_focused()

    def test_canvas_viewport_has_focus_after_click_in_iframe(self, page: Page):
        """canvas-viewport in the embedded iframe gets focus after clicking.

        After the pointerdown fix the iframe's document.activeElement must
        be #canvas-viewport, enabling keyboard events in the iframe document.
        """
        page.goto(SMALL_PAGE, wait_until="networkidle")
        frame = get_editor_frame(page)

        canvas = frame.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)
        canvas.click()

        has_focus = frame.evaluate(
            "() => document.activeElement"
            " === document.getElementById('canvas-viewport')"
        )
        assert has_focus, (
            "canvas-viewport must have focus in the iframe after clicking the canvas"
        )

    def test_keyboard_shortcut_fires_after_canvas_click_in_iframe(self, page: Page):
        """Cmd/Ctrl+Z (undo) produces a canvas message after clicking the iframe canvas.

        Clicking inside the iframe must route subsequent page.keyboard events
        to the iframe document, proving keyboard shortcuts work end-to-end.
        Uses Meta (Cmd) on macOS to match the editor's platform detection.
        """
        page.goto(SMALL_PAGE, wait_until="networkidle")
        frame = get_editor_frame(page)

        canvas = frame.locator("#canvas-viewport")
        canvas.wait_for(state="visible", timeout=5000)
        canvas.click()

        is_mac = frame.evaluate(
            "() => /Mac/i.test(navigator.platform || navigator.userAgent)"
        )
        modifier = "Meta" if is_mac else "Control"
        page.keyboard.press(f"{modifier}+z")

        msg = frame.locator("#menu-state-copy")
        expect(msg).to_have_text(
            re.compile(r"(undo applied|nothing to undo)", re.IGNORECASE),
            timeout=3000,
        )
