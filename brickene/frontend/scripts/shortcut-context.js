(() => {
  const frontend = window.BrickeneFrontend;
  const { dom } = frontend;

  function isInputTarget(target) {
    return target instanceof Element && Boolean(
      target.isContentEditable || target.closest('input, select, textarea, [role="textbox"]'),
    );
  }

  function isInteractiveTarget(target) {
    return isInputTarget(target) || (target instanceof Element && Boolean(
      target.closest('button, label, a[href], summary, [role="button"], [role="menuitem"]'),
    ));
  }

  function getShortcutContext(target = document.activeElement) {
    const ui = frontend.getUiState();
    const inputFocus = isInputTarget(target);
    const controlFocus = isInteractiveTarget(target);

    return {
      inputFocus,
      controlFocus,
      canvasFocus: !controlFocus && Boolean(dom.canvasViewport?.contains(target)),
      canvasBusy: Boolean(ui.componentInteraction || ui.canvasPanState),
      hasSelection: Boolean(ui.selectedNodeIds.size || ui.selectedEdgeIds.size),
      portHovered: Boolean(ui.hoveredPort),
      portCommandFocus: target === dom.portCommandInput && Boolean(dom.portCommandPanel && !dom.portCommandPanel.hidden),
      nodeCommandFocus: target instanceof Element && target.matches(".context-portal-query-input")
        && Boolean(dom.canvasNodeCategoryMenu?.contains(target)),
      embedded: window.parent !== window,
    };
  }

  frontend.isInteractiveTarget = isInteractiveTarget;
  frontend.getShortcutContext = getShortcutContext;
})();
