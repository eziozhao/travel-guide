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
