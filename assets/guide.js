for (const list of document.querySelectorAll('[role=tablist]')) {
  const tabs = [...list.children];
  function select(target) {
    for (const tab of tabs) {
      const active = target === tab;
      tab.setAttribute('aria-selected', String(active));
      tab.tabIndex = active ? 0 : -1;
      document.getElementById(tab.getAttribute('aria-controls')).hidden = !active;
    }
    target.focus();
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => select(tab));
    tab.addEventListener('keydown', event => {
      const index = {ArrowLeft: i-1, ArrowRight: i+1, Home: 0, End: tabs.length-1}[event.key];
      if (index === undefined) return;
      event.preventDefault();
      select(tabs[(index+tabs.length)%tabs.length]);
    });
  });
}
let closed = [];
window.addEventListener('beforeprint', () => {
  closed = [...document.querySelectorAll('details:not([open])')];
  closed.forEach(d => d.open = true);
});
window.addEventListener('afterprint', () => closed.forEach(d => d.open = false));

// A cross-origin iframe load event does not establish that a route was rendered.
function displayMapMode() {
  for (const shot of document.querySelectorAll('details.map-backup')) {
    const frame = shot.previousElementSibling?.previousElementSibling;
    if (!frame?.classList.contains('live-map')) continue;
    frame.hidden = !navigator.onLine;
    shot.open = !navigator.onLine;
  }
}
displayMapMode();
window.addEventListener('offline', displayMapMode);
window.addEventListener('online', displayMapMode);
