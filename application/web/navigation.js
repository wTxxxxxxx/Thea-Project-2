const views = ['chat', 'history', 'benchmark'];

function showView() {
  const hash = location.hash.slice(1);
  const active = views.includes(hash) ? hash : 'chat';
  for (const name of views) {
    document.getElementById(name + '-view').hidden = name !== active;
    const link = document.querySelector('nav a[href="#' + name + '"]');
    if (name === active) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
}

showView();
window.addEventListener('hashchange', showView);
